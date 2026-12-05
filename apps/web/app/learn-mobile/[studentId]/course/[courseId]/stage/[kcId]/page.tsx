import { LearnMobileTutor } from "@/components/learn/LearnMobileTutor";
import { api } from "@/lib/api";
import type { KcChatSummary, KcProgress, KcTutorCourse, KcTutorSession } from "@/lib/kc";
import { explicitKcModel, kcModel } from "@/lib/kc-models";
import { learnMobileCoursePath, tutorForSession } from "@/lib/learn-mobile";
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
      const matches = chats
        .filter((chat) => chat.kc_id === kcId && chat.course_id === courseId)
        .sort((a, b) => b.updated_at.localeCompare(a.updated_at));
      const inProg = matches.find((chat) => chat.status === "in_progress");
      if (inProg) {
        session = await api<KcTutorSession>(`/kc/tutor/sessions/${inProg.id}`);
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
    }
  } catch (err) {
    error = err instanceof Error ? err.message : "The tutor service is not reachable.";
  }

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
    />
  );
}
