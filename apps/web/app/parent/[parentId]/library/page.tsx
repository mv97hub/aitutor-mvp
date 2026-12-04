import { ParentLibrary } from "@/components/parent/ParentLibrary";
import { ParentMissing } from "@/components/parent/ParentMissing";
import { api } from "@/lib/api";
import { type LibraryPage } from "@/lib/parent-library";
import { knownId, type Parent } from "@/lib/parent";
import type { Student } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata = { title: "Course Library · AI Tutor" };

const EMPTY: LibraryPage = { total: 0, page: 1, page_size: 50, courses: [] };

export default async function ParentLibraryPage({ params }: { params: Promise<{ parentId: string }> }) {
  const { parentId: raw } = await params;
  const parentId = knownId(raw);
  if (!parentId) return <ParentMissing title="That parent was not found." detail="Pick someone from the parent list." />;
  let parent: Parent | null = null;
  let learners: Student[] = [];
  let initial = EMPTY;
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
    initial = await api<LibraryPage>(`/parents/${parentId}/library`);
  } catch (err) {
    error = err instanceof Error ? err.message : "The library could not be loaded.";
  }
  return <ParentLibrary parent={parent} learners={learners} initial={initial} error={error} />;
}
