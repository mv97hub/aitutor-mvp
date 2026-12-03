import { ParentCourses } from "@/components/parent/ParentCourses";
import { ParentMissing } from "@/components/parent/ParentMissing";
import { api } from "@/lib/api";
import { knownId, type Parent, type ParentCourse } from "@/lib/parent";
import type { Student } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata = { title: "Parent courses · AI Tutor" };

export default async function ParentCoursesPage({ params }: { params: Promise<{ parentId: string }> }) {
  const { parentId: raw } = await params;
  const parentId = knownId(raw);
  if (!parentId) return <ParentMissing title="That parent was not found." detail="Pick someone from the parent list." />;
  let parent: Parent | null = null;
  let learners: Student[] = [];
  let courses: ParentCourse[] = [];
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
  try {
    courses = await api<ParentCourse[]>(`/parents/${parentId}/courses`);
  } catch (err) {
    error = err instanceof Error ? err.message : "Your courses could not be loaded.";
  }
  return <ParentCourses parent={parent} learners={learners} courses={courses} error={error} />;
}
