"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { AdminFrame } from "@/components/admin/AdminFrame";
import { when } from "@/components/KcSessionView";
import { api } from "@/lib/api";
import { testerFeedbackChatPath, testerNotePreview, type TesterNote } from "@/lib/tester-feedback";
import type { Student } from "@/lib/types";

function messageOf(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

export function TesterFeedbackList({
  initialStudents,
  initialError,
}: {
  initialStudents: Student[];
  initialError: string | null;
}) {
  const [students] = useState(initialStudents);
  const [studentId, setStudentId] = useState("");
  const [courseId, setCourseId] = useState("");
  const [includeTest, setIncludeTest] = useState(true);
  const [notes, setNotes] = useState<TesterNote[]>([]);
  const [error, setError] = useState(initialError);

  useEffect(() => {
    const params = new URLSearchParams();
    if (includeTest) params.set("include_test", "true");
    else params.set("include_test", "false");
    let cancelled = false;
    api<TesterNote[]>(`/kc/tester-notes?${params.toString()}`)
      .then((next) => {
        if (!cancelled) setNotes(next);
      })
      .catch((err) => {
        if (!cancelled) setError(messageOf(err));
      });
    return () => {
      cancelled = true;
    };
  }, [includeTest]);

  const children = students.filter((student) => includeTest || !student.is_test);
  const courses = useMemo(() => {
    const titles = new Map<string, string>();
    for (const note of notes) {
      if (!titles.has(note.goal_id)) titles.set(note.goal_id, note.course_title || "Course");
    }
    return [...titles.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [notes]);

  const childFilter = children.some((student) => student.id === studentId) ? studentId : "";
  const courseFilter = courses.some(([id]) => id === courseId) ? courseId : "";
  const visible = notes.filter((note) => {
    if (childFilter && note.student_id !== childFilter) return false;
    if (courseFilter && note.goal_id !== courseFilter) return false;
    return true;
  });

  return (
    <AdminFrame
      current="tester-feedback"
      sidebar={
        <>
          <label>
            Child
            <select
              value={childFilter}
              onChange={(event) => setStudentId(event.target.value)}
            >
              <option value="">Everyone</option>
              {children.map((student) => (
                <option key={student.id} value={student.id}>
                  {student.display_name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Course
            <select value={courseFilter} onChange={(event) => setCourseId(event.target.value)}>
              <option value="">Every course</option>
              {courses.map(([id, title]) => (
                <option key={id} value={id}>
                  {title}
                </option>
              ))}
            </select>
          </label>
          <label className="safety-filter">
            <input
              type="checkbox"
              checked={includeTest}
              onChange={(event) => setIncludeTest(event.target.checked)}
            />
            Show test children
          </label>
        </>
      }
    >
      <article className="transcript-view">
        <header className="parent-work-head">
          <h1>Tester feedback</h1>
          <p>Notes written during a lesson. A row opens that chat at the moment they sent it.</p>
        </header>
        {error ? (
          <div className="banner" role="alert">
            <p>{error}</p>
          </div>
        ) : null}
        <ul className="ds-list" aria-label="Tester feedback">
          {visible.length === 0 ? <li className="ds-quiet">No tester feedback yet.</li> : null}
          {visible.map((note) => (
            <li key={note.id}>
              <Link href={testerFeedbackChatPath(note.session_id, note.id)} className="ds-row">
                <strong>
                  {when(note.created_at)} · {note.display_name}
                </strong>
                <small>
                  {note.course_title} · {note.kc_title} · {note.step_label}
                  {note.tutor_model ? ` · ${note.tutor_model}` : ""}
                </small>
                <small>{testerNotePreview(note.note)}</small>
              </Link>
            </li>
          ))}
        </ul>
      </article>
    </AdminFrame>
  );
}
