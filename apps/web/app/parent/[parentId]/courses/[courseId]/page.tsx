import { ParentBuilder } from "@/components/parent/builder/ParentBuilder";
import { ParentMissing } from "@/components/parent/ParentMissing";
import { api } from "@/lib/api";
import { builderKeysFromEnv, type ParentBuilderCourse } from "@/lib/parent-builder";
import { knownId, type Parent } from "@/lib/parent";
import type { Student } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata = { title: "Build a course · AI Tutor" };

export default async function ParentBuilderPage({
  params,
}: {
  params: Promise<{ parentId: string; courseId: string }>;
}) {
  const { parentId: rawParent, courseId: rawCourse } = await params;
  const parentId = knownId(rawParent);
  const courseId = knownId(rawCourse);
  if (!parentId || !courseId) {
    return <ParentMissing title="That course was not found." detail="Pick a course from your list." />;
  }
  let parent: Parent | null = null;
  let learners: Student[] = [];
  let course: ParentBuilderCourse | null = null;
  let error: string | null = null;
  try {
    parent = await api<Parent>(`/parents/${parentId}`);
    learners = await api<Student[]>(`/parents/${parentId}/students`);
  } catch (err) {
    error = err instanceof Error ? err.message : "The tutor service is not reachable.";
  }
  if (!parent) {
    return <ParentMissing title="That parent was not found." detail={error || "Pick someone from the parent list."} />;
  }
  try {
    course = await api<ParentBuilderCourse>(`/parents/${parentId}/courses/${courseId}`);
  } catch (err) {
    error = err instanceof Error ? err.message : "That course could not be opened.";
  }
  if (!course) {
    return <ParentMissing title="That course was not found." detail={error || "Pick a course from your list."} />;
  }
  return (
    <ParentBuilder
      parent={parent}
      learners={learners}
      course={course}
      keys={builderKeysFromEnv({
        OPENAI_API_KEY: process.env.OPENAI_API_KEY,
        OPENROUTER_API_KEY: process.env.OPENROUTER_API_KEY,
      })}
    />
  );
}
