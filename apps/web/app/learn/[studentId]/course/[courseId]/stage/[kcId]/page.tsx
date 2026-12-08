import { redirect } from "next/navigation";

import { KcTutor } from "@/components/KcTutor";
import { api } from "@/lib/api";
import type { KcChatSummary, KcDebugVariable, KcProgress, KcTutorCourse, KcTutorSession } from "@/lib/kc";
import { loadSessionDebug, type KcDebugTurn } from "@/lib/kc-debug";
import { learnStagePath } from "@/lib/learn";
import { stageSessionAction } from "@/lib/stage-session";
import type { Student, TutorProfile } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata = { title: "Stage Studio · AI Tutor" };

export default async function StageStudioPage({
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
  let variables: KcDebugVariable[] = [];
  let turns: KcDebugTurn[] = [];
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
        redirectTo = learnStagePath("/learn", studentId, courseId, kcId, session.id);
        if (query.model) redirectTo += `&model=${encodeURIComponent(query.model)}`;
      }
    }
    if (session) {
      try {
        const loaded = await loadSessionDebug(session.id);
        variables = loaded.variables;
        turns = loaded.turns;
      } catch {
        variables = [];
        turns = [];
      }
    }
  } catch (err) {
    error = err instanceof Error ? err.message : "The tutor service is not reachable.";
    redirectTo = null;
  }
  if (redirectTo) redirect(redirectTo);

  return (
    <KcTutor
      variant="learn"
      students={students}
      courses={courses}
      tutorProfiles={tutorProfiles}
      studentId={studentId}
      courseId={courseId}
      kcId={kcId}
      model={query.model ?? ""}
      progress={progress}
      session={session}
      error={error}
      variables={variables}
      turns={turns}
      coursePathHref={`/learn/${studentId}/course/${courseId}`}
    />
  );
}
