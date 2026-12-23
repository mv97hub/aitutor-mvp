import { redirect } from "next/navigation";

import { LearnMobileTutor } from "@/components/learn/LearnMobileTutor";
import { api } from "@/lib/api";
import type { KcChatSummary, KcProgress, KcTutorCourse, KcTutorSession } from "@/lib/kc";
import { explicitKcModel, kcModel } from "@/lib/kc-models";
import { learnStagePath } from "@/lib/learn";
import { learnMobileCoursePath, tutorForSession } from "@/lib/learn-mobile";
import { stageSessionAction } from "@/lib/stage-session";
import type { Student, TutorProfile } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata = { title: "Stage Studio · AI Tutor" };

export default async function MobileStageStudioPage({
  params,
  searchParams,
}: {
  params: Promise<{ studentId: string; courseId: string; kcId: string }>;
  searchParams: Promise<{ session?: string; model?: string; error?: string }>;
}) {
  const { studentId, courseId, kcId } = await params;
  const query = await searchParams;
  let students: Student[] = [];
  let courses: KcTutorCourse[] = [];
  let tutorProfiles: TutorProfile[] = [];
  let progress: KcProgress | null = null;
  let session: KcTutorSession | null = null;
  let error: string | null = query.error ? decodeURIComponent(query.error) : null;
  let redirectTo: string | null = null;

  try {
    [students, courses, tutorProfiles, progress] = await Promise.all([
      api<Student[]>("/students"),
      api<KcTutorCourse[]>(`/kc/tutor/courses?student_id=${encodeURIComponent(studentId)}`),
      api<TutorProfile[]>("/tutor-profiles").catch(() => []),
      api<KcProgress>(`/kc/tutor/courses/${courseId}?student_id=${encodeURIComponent(studentId)}`),
    ]);
    const course = courses.find((item) => item.id === courseId) ?? null;
    const tutorId = course?.tutor?.id;

    if (query.session) {
      session = await api<KcTutorSession>(`/kc/tutor/sessions/${query.session}`);
    } else {
      const chats = await api<KcChatSummary[]>(`/kc/sessions?student_id=${encodeURIComponent(studentId)}`);
      const action = stageSessionAction(chats, courseId, kcId);
      if (action.kind === "load") {
        session = await api<KcTutorSession>(`/kc/tutor/sessions/${action.sessionId}`);
      } else {
        session = await api<KcTutorSession>("/kc/tutor/sessions", {
          method: "POST",
          body: JSON.stringify({
            student_id: studentId,
            course_id: courseId,
            kc_id: kcId,
            tutor_profile_id: tutorId,
            fast_open: true,
          }),
        });
      }
      if (session?.id) {
        redirectTo = learnStagePath("/learn-mobile", studentId, courseId, kcId, session.id);
        if (query.model) redirectTo += `&model=${encodeURIComponent(query.model)}`;
      }
    }
  } catch (err) {
    error = err instanceof Error ? err.message : "The tutor service is not reachable.";
    redirectTo = null;
  }
  if (redirectTo) redirect(redirectTo);

  const learner = students.find((item) => item.id === studentId) ?? null;
  const course = courses.find((item) => item.id === courseId) ?? null;
  return (
    <LearnMobileTutor
      studentId={studentId}
      courseId={courseId}
      courseTitle={course?.title || progress?.title || "Course"}
      stars={course?.stars ?? progress?.stars ?? 0}
      progress={progress}
      session={session}
      error={error}
      tutor={tutorForSession(tutorProfiles, session, learner?.preferred_tutor_profile_id)}
      model={explicitKcModel(query.model) || kcModel(learner?.tutor_model || learner?.child_profile?.tutor_model)}
      coursePathHref={learnMobileCoursePath(studentId, courseId)}
      learner={learner}
      course={course}
    />
  );
}
