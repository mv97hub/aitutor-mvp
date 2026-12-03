"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { ParentFrame } from "@/components/parent/ParentFrame";
import { api } from "@/lib/api";
import {
  PARENT_COURSE_AGES,
  PARENT_COURSE_TITLE_MAX,
  parentBuilder,
  parentCourseAges,
  parentCourseLine,
  parentDraftNote,
  splitParentCourses,
  type Parent,
  type ParentCourse,
} from "@/lib/parent";
import type { Student } from "@/lib/types";

/** The Courses tab: a parent's drafts and published courses. This page calls no model. */
export function ParentCourses({
  parent,
  learners,
  courses: loaded,
  error,
}: {
  parent: Parent;
  learners: Student[];
  courses: ParentCourse[];
  error: string | null;
}) {
  const router = useRouter();
  const [courses, setCourses] = useState<ParentCourse[]>(loaded);
  const [childId, setChildId] = useState<string | null>(learners.length === 1 ? learners[0].id : null);
  const [adding, setAdding] = useState(false);
  const [title, setTitle] = useState("");
  const [agesChoice, setAgesChoice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(error);
  const [notice, setNotice] = useState("");
  const startRef = useRef<HTMLButtonElement>(null);
  const draftsRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    setCourses(loaded);
  }, [loaded]);

  const child = learners.find((learner) => learner.id === childId) ?? null;
  const ages = agesChoice ?? parentCourseAges(child?.age_band);
  const { drafts, published } = splitParentCourses(courses);

  function closeForm() {
    setAdding(false);
    setTitle("");
    setAgesChoice(null);
    startRef.current?.focus();
  }

  async function create(event: React.FormEvent) {
    event.preventDefault();
    const cleaned = title.trim();
    if (!cleaned || saving) return;
    setSaving(true);
    setProblem(null);
    setNotice("");
    try {
      const made = await api<ParentCourse>(`/parents/${parent.id}/courses`, {
        method: "POST",
        body: JSON.stringify({ title: cleaned, audience: ages }),
      });
      setAdding(false);
      setTitle("");
      setAgesChoice(null);
      router.push(parentBuilder(parent.id, made.id));
      router.refresh();
    } catch (err) {
      setProblem(err instanceof Error ? err.message : "The draft could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  async function remove(course: ParentCourse) {
    if (deletingId) return;
    setDeletingId(course.id);
    setProblem(null);
    setNotice("");
    try {
      await api<{ deleted: boolean }>(`/parents/${parent.id}/courses/${course.id}`, { method: "DELETE" });
      setCourses((current) => current.filter((item) => item.id !== course.id));
      setNotice(`Deleted the draft "${course.title}".`);
      draftsRef.current?.focus();
      router.refresh();
    } catch (err) {
      setProblem(err instanceof Error ? err.message : "The draft could not be deleted.");
    } finally {
      setDeletingId(null);
      setConfirmId(null);
    }
  }

  return (
    <ParentFrame
      parentId={parent.id}
      parentName={parent.name}
      studentId={childId}
      learners={learners}
      onStudentChange={setChildId}
      current="courses"
    >
      <div className="parent-work parent-courses">
        <header className="parent-work-head">
          <h1>Courses</h1>
          <p>Build a course for your child. A published course appears on every child&apos;s learning page.</p>
        </header>

        {problem ? (
          <div className="banner" role="alert">
            <p>{problem}</p>
          </div>
        ) : null}
        <p className="parent-courses-notice" role="status" aria-live="polite">
          {notice}
        </p>

        <section className="parent-courses-start" aria-label="Build a course">
          <div className="parent-courses-start-text">
            <h2>Build a course</h2>
            <p>
              Name the course, say what your child should learn, and choose how deep it goes. Planning the outline
              comes in a later version.
            </p>
          </div>
          {adding ? (
            <form className="parent-courses-form" onSubmit={(event) => void create(event)}>
              <label className="learn-field">
                <span>Course name</span>
                <input
                  type="text"
                  name="course-title"
                  value={title}
                  maxLength={PARENT_COURSE_TITLE_MAX}
                  autoFocus
                  required
                  placeholder="For example, Fractions: comparing and adding"
                  onChange={(event) => setTitle(event.target.value)}
                />
              </label>
              <label className="learn-field">
                <span>Ages</span>
                <select name="course-ages" value={ages} onChange={(event) => setAgesChoice(event.target.value)}>
                  {PARENT_COURSE_AGES.map((band) => (
                    <option key={band} value={band}>
                      Ages {band}
                    </option>
                  ))}
                </select>
              </label>
              <p className="learn-quiet">
                {child && agesChoice === null
                  ? `Set from ${child.display_name}'s age. You can change it.`
                  : "Every child can open a published course, whatever their age."}
              </p>
              <div className="parent-courses-actions">
                <button className="learn-btn primary" type="submit" disabled={saving || title.trim().length === 0}>
                  {saving ? "Saving…" : "Save draft"}
                </button>
                <button className="learn-btn ghost" type="button" onClick={closeForm} disabled={saving}>
                  Cancel
                </button>
              </div>
            </form>
          ) : (
            <button ref={startRef} className="learn-btn primary parent-courses-big" type="button" onClick={() => setAdding(true)}>
              Build a course
            </button>
          )}
        </section>

        <section className="parent-courses-group" aria-labelledby="parent-courses-drafts">
          <h2 id="parent-courses-drafts" ref={draftsRef} tabIndex={-1}>
            Pick up where you left off
          </h2>
          {drafts.length === 0 ? (
            <p className="learn-quiet">You have no drafts. A course you start is saved here until you publish it.</p>
          ) : (
            <ul className="parent-courses-list">
              {drafts.map((course) => {
                const note = parentDraftNote(course);
                const confirming = confirmId === course.id;
                const deleting = deletingId === course.id;
                return (
                  <li key={course.id} className="parent-course">
                    <div className="parent-course-head">
                      <h3>{course.title}</h3>
                      <span className="copilot-badge is-warn">{course.published_at ? "Not live" : "Draft"}</span>
                    </div>
                    <p className="learn-quiet">{parentCourseLine(course)}</p>
                    {note ? <p className="learn-quiet">{note}</p> : null}
                    {course.can_delete && confirming ? (
                        <div className="parent-course-confirm" role="group" aria-label={`Delete ${course.title}`}>
                          <p>Delete this draft? It cannot be brought back.</p>
                          <div className="parent-courses-actions">
                            <button
                              className="learn-btn parent-course-danger"
                              type="button"
                              autoFocus
                              disabled={deleting}
                              onClick={() => void remove(course)}
                            >
                              {deleting ? "Deleting…" : "Yes, delete it"}
                            </button>
                            <button
                              className="learn-btn ghost"
                              type="button"
                              disabled={deleting}
                              onClick={() => setConfirmId(null)}
                            >
                              Keep it
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div className="parent-courses-actions">
                          <Link className="learn-btn primary" href={parentBuilder(parent.id, course.id)}>
                            Continue
                          </Link>
                          {course.can_delete ? (
                            <button
                              className="learn-btn"
                              type="button"
                              disabled={deletingId !== null}
                              aria-label={`Delete draft: ${course.title}`}
                              onClick={() => setConfirmId(course.id)}
                            >
                              Delete draft
                            </button>
                          ) : null}
                        </div>
                      )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="parent-courses-group" aria-labelledby="parent-courses-published">
          <h2 id="parent-courses-published">Published by you</h2>
          {published.length === 0 ? (
            <p className="learn-quiet">Nothing published yet.</p>
          ) : (
            <ul className="parent-courses-list">
              {published.map((course) => (
                <li key={course.id} className="parent-course">
                  <div className="parent-course-head">
                    <h3>{course.title}</h3>
                    <span className="copilot-badge is-good">Published</span>
                  </div>
                  <p className="learn-quiet">{parentCourseLine(course)}</p>
                  <p className="learn-quiet">Visible to every child under Start a new course.</p>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </ParentFrame>
  );
}
