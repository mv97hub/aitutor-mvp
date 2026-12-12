import { TesterFeedbackList } from "@/components/admin/TesterFeedbackList";
import { api } from "@/lib/api";
import type { Student } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata = { title: "Tester feedback · Administration · AI Tutor" };

export default async function TesterFeedbackPage() {
  let students: Student[] = [];
  let error: string | null = null;
  try {
    students = await api<Student[]>("/students?include_test=true");
  } catch (err) {
    error = err instanceof Error ? err.message : "The tutor service is not reachable.";
  }
  return <TesterFeedbackList initialStudents={students} initialError={error} />;
}
