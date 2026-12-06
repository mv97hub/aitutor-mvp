import { KcTutor } from "@/components/KcTutor";
import { api } from "@/lib/api";
import type { KcChatSummary, KcDebugVariable, KcProgress, KcTutorCourse, KcTutorSession } from "@/lib/kc";
import { loadSessionDebug, type KcDebugTurn } from "@/lib/kc-debug";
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
  }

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
