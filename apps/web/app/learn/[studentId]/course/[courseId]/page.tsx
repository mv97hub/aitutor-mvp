import { redirect } from "next/navigation";

import { KcTutor } from "@/components/KcTutor";
import { CoursePathHub } from "@/components/learn/path/CoursePathHub";
import { api } from "@/lib/api";
import type { KcChatSummary, KcDebugVariable, KcProgress, KcTutorCourse, KcTutorSession } from "@/lib/kc";
import { loadSessionDebug, type KcDebugTurn } from "@/lib/kc-debug";
import { learnCoursePath, resolveCourseTutor } from "@/lib/learn";
import type { Student, TutorProfile } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata = { title: "Course Path · AI Tutor" };

export default async function CourseTutorPage({
  params,
  searchParams,
}: {
  params: Promise<{ studentId: string; courseId: string }>;
  searchParams: Promise<{ session?: string; kc?: string; model?: string; error?: string }>;
}) {
  const { studentId, courseId } = await params;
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

    // Legacy deep-link support: `?session=<id>` or `?kc=<id>` opens Stage Studio directly.
    if (query.session && !query.kc) {
      session = await api<KcTutorSession>(`/kc/tutor/sessions/${query.session}`);
      if (session.course_id !== courseId) {
        session = null;
        error = "That session belongs to another course.";
      }
    } else if (query.kc) {
      const chats = await api<KcChatSummary[]>(`/kc/sessions?student_id=${encodeURIComponent(studentId)}`);
      const matches = chats
        .filter((chat) => chat.kc_id === query.kc && chat.course_id === courseId)
        .sort((a, b) => b.updated_at.localeCompare(a.updated_at));
      const existing = matches.find((chat) => chat.status === "in_progress") ?? matches[0];
      if (existing && existing.status === "completed") {
        session = await api<KcTutorSession>(`/kc/tutor/sessions/${existing.id}`);
      } else {
        session = await api<KcTutorSession>("/kc/tutor/sessions", {
          method: "POST",
          body: JSON.stringify({
            student_id: studentId,
            course_id: courseId,
            kc_id: query.kc,
            tutor_profile_id: tutorId,
          }),
        });
      }
      redirectTo = learnCoursePath(studentId, courseId, { session: session.id });
    }
    if (!redirectTo && session) {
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

  // Default Duolingo-for-Anything Course Path Hub when no explicit `?session=` or `?kc=` is requested!
  if (!query.session && !query.kc && progress) {
    const student = students.find((item) => item.id === studentId) ?? null;
    const course = courses.find((item) => item.id === courseId) ?? null;
    const activeTutor = resolveCourseTutor(tutorProfiles, course?.tutor, student?.preferred_tutor_profile_id);
    return (
      <CoursePathHub
        studentId={studentId}
        courseId={courseId}
        progress={progress}
        tutor={activeTutor}
      />
    );
  }

  return (
    <KcTutor
      variant="learn"
      students={students}
      courses={courses}
      tutorProfiles={tutorProfiles}
      studentId={studentId}
      courseId={courseId}
      kcId={query.kc ?? session?.kc_id ?? ""}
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
