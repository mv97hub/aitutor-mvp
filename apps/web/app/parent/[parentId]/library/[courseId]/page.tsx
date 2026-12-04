import { ParentLibraryCourse } from "@/components/parent/ParentLibraryCourse";
import { ParentMissing } from "@/components/parent/ParentMissing";
import { api } from "@/lib/api";
import { type LibraryDetail } from "@/lib/parent-library";
import { knownId, type Parent } from "@/lib/parent";
import type { Student } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata = { title: "Course Library · AI Tutor" };

export default async function ParentLibraryCoursePage({
  params,
}: {
  params: Promise<{ parentId: string; courseId: string }>;
}) {
  const { parentId: rawParent, courseId: rawCourse } = await params;
  const parentId = knownId(rawParent);
  const courseId = knownId(rawCourse);
  if (!parentId || !courseId) {
    return <ParentMissing title="That course was not found." detail="Pick a course from the library." />;
  }
  let parent: Parent | null = null;
  let learners: Student[] = [];
  let error: string | null = null;
  try {
    [parent, learners] = await Promise.all([
      api<Parent>(`/parents/${parentId}`),
      api<Student[]>(`/parents/${parentId}/students`),
    ]);
  } catch (err) {
    error = err instanceof Error ? err.message : "The tutor service is not reachable.";
  }
  if (!parent) {
    return <ParentMissing title="That parent was not found." detail={error || "Pick someone from the parent list."} />;
  }
  let course: LibraryDetail | null = null;
  try {
    course = await api<LibraryDetail>(`/parents/${parentId}/library/${courseId}`);
  } catch (err) {
    error = err instanceof Error ? err.message : "That course could not be opened.";
  }
  if (!course) {
    return <ParentMissing title="That course was not found." detail={error || "Pick a course from the library."} />;
  }
  return <ParentLibraryCourse parent={parent} learners={learners} course={course} />;
}
