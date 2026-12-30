"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";

import { ParentFrame } from "@/components/parent/ParentFrame";
import { api } from "@/lib/api";
import {
  COMMENT_LIMIT,
  RATE_AFTER_START,
  activityLabel,
  completionCopy,
  lessonMeta,
  makerLine,
  ratingCopy,
  starWords,
  unitHeading,
  type LibraryComment,
  type LibraryDetail,
  type LibraryLesson,
} from "@/lib/parent-library";
import { lessonCountLabel, parentBuilder, parentCourseDay, parentLibrary, type Parent } from "@/lib/parent";
import type { Student } from "@/lib/types";

/** A published course. Rating is this parent's stars and comment. Assign does nothing. */
export function ParentLibraryCourse({
  parent,
  learners,
  course: initial,
}: {
  parent: Parent;
  learners: Student[];
  course: LibraryDetail;
}) {
  const [childId, setChildId] = useState<string | null>(learners.length === 1 ? learners[0].id : null);
  const [course, setCourse] = useState(initial);
  const first = course.units.flatMap((unit) => unit.lessons)[0];
  const [openId, setOpenId] = useState(first?.id ?? "");
  const day = parentCourseDay(course.published_at);
  const completion = completionCopy(course.starts, course.finished, course.completion_sentence);
  const rating = ratingCopy(course.rating_average, course.rating_count);
  let unitNumber = 0;

  return (
    <ParentFrame
      parentId={parent.id}
      parentName={parent.name}
      studentId={childId}
      learners={learners}
      onStudentChange={setChildId}
      current="library"
    >
      <div className="parent-work">
        <div className="lib">
          <Link className="lib-back" href={parentLibrary(parent.id)}>
            ← Course Library
          </Link>
          <header className="parent-work-head">
            <h1>{course.title}</h1>
            {course.description ? <p>{course.description}</p> : null}
          </header>
          <p className="lib-kicker">
            <strong>{makerLine(course)}</strong>
            <span>Ages {course.audience}</span>
            <span>{lessonCountLabel(course.lesson_count)}</span>
            {day ? <span>Published {day}</span> : null}
            {course.yours ? <span className="copilot-badge is-good">Yours</span> : null}
          </p>
          {course.yours ? (
            <p className="lib-note">
              <Link href={parentBuilder(parent.id, course.id)}>Edit this course</Link>
            </p>
          ) : null}

          <div className="lib-stats">
            <div className="lib-stat">
              {completion.headline ? (
                <b className={completion.headline === "—" ? "lib-dash" : undefined}>{completion.headline}</b>
              ) : null}
              {completion.detail ? <span>{completion.detail}</span> : null}
              {completion.note ? <span>{completion.note}</span> : null}
            </div>
            <div className="lib-stat">
              {rating.empty ? (
                <span>{rating.detail}</span>
              ) : (
                <>
                  <b>{rating.headline}</b>
                  {rating.detail ? <span>{rating.detail}</span> : null}
                </>
              )}
            </div>
          </div>

          <div className="lib-detail">
            <div>
              <section aria-label="What's in this course">
                <h2>What&apos;s in this course</h2>
                <p className="lib-note">Each lesson lists its activities. The first lesson is open.</p>
                {course.units.length === 0 || course.units.every((unit) => unit.lessons.length === 0) ? (
                  <p>This course has no lessons yet.</p>
                ) : null}
                {course.units.map((unit, index) => {
                  const heading = unit.title.trim() ? unitHeading(++unitNumber, unit.title) : "";
                  return (
                    <div className="lib-unit" key={`${unit.title}-${index}`}>
                      {heading ? (
                        <div className="lib-unit-head">
                          <strong>{heading}</strong>
                          <span>{lessonCountLabel(unit.lessons.length)}</span>
                        </div>
                      ) : null}
                      {unit.lessons.map((lesson) => (
                        <LessonRow
                          key={lesson.id}
                          lesson={lesson}
                          open={lesson.id === openId}
                          onToggle={() => setOpenId(lesson.id === openId ? "" : lesson.id)}
                        />
                      ))}
                    </div>
                  );
                })}
              </section>
              <Comments comments={course.comments} />
            </div>
            <aside className="lib-side">
              <YourRating parentId={parent.id} course={course} onSaved={setCourse} />
              <section className="lib-later" aria-label="Assign to a child">
                <p className="lib-tagline">Later</p>
                <h2>Assign to a child</h2>
                <p>Coming later. This will let you point one of your children at this course.</p>
                <div className="lib-actions">
                  <button className="learn-btn lib-assign" type="button" disabled>
                    Assign to a child
                  </button>
                </div>
              </section>
            </aside>
          </div>
        </div>
      </div>
    </ParentFrame>
  );
}

function YourRating({
  parentId,
  course,
  onSaved,
}: {
  parentId: string;
  course: LibraryDetail;
  onSaved: (next: LibraryDetail) => void;
}) {
  const locked = !course.can_rate;
  const [stars, setStars] = useState<number | null>(course.my_rating?.stars ?? null);
  const [comment, setComment] = useState(course.my_rating?.comment ?? "");
  const [problem, setProblem] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (locked || stars == null || saving) return;
    setSaving(true);
    try {
      const next = await api<LibraryDetail>(`/parents/${parentId}/library/${course.id}/rating`, {
        method: "PUT",
        body: JSON.stringify({ stars, comment }),
      });
      setStars(next.my_rating?.stars ?? stars);
      setComment(next.my_rating?.comment ?? "");
      setProblem(null);
      onSaved(next);
    } catch (err: unknown) {
      setProblem(err instanceof Error ? err.message : "The rating could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="lib-rate" aria-label="Your rating">
      <h2>Your rating</h2>
      {locked ? <p>{RATE_AFTER_START}</p> : null}
      <form onSubmit={save}>
        <div className="lib-stars" role="radiogroup" aria-label="Stars">
          {[1, 2, 3, 4, 5].map((n) => (
            <button
              key={n}
              type="button"
              role="radio"
              className={`lib-chip${stars === n ? " is-on" : ""}`}
              aria-checked={stars === n}
              disabled={locked}
              onClick={() => setStars(n)}
            >
              {stars === n ? (
                <span className="lib-check" aria-hidden="true">
                  ✓
                </span>
              ) : null}
              {n}
            </button>
          ))}
          <span className="lib-star-words">{starWords(stars)}</span>
        </div>
        <label className="lib-comment">
          <span className="lib-label">Comment</span>
          <textarea
            className="lib-comment-box"
            name="library-comment"
            maxLength={COMMENT_LIMIT}
            rows={4}
            value={comment}
            disabled={locked}
            onChange={(event) => setComment(event.target.value.slice(0, COMMENT_LIMIT))}
          />
        </label>
        <p className="lib-quiet">
          {comment.length} of {COMMENT_LIMIT}
        </p>
        {problem ? (
          <p className="lib-rate-error" role="alert">
            {problem}
          </p>
        ) : null}
        <div className="lib-actions">
          <button className="learn-btn primary" type="submit" disabled={locked || stars == null || saving}>
            {saving ? "Saving…" : "Save rating"}
          </button>
        </div>
      </form>
    </section>
  );
}

function Comments({ comments }: { comments: LibraryComment[] }) {
  return (
    <section className="lib-comments" aria-label="What other parents wrote">
      <h2>What other parents wrote</h2>
      {comments.length === 0 ? <p className="lib-note">No comments yet.</p> : null}
      <ul>
        {comments.map((item, index) => {
          const day = parentCourseDay(item.updated_at);
          return (
            <li className="lib-comment-row" key={`${item.updated_at}-${item.parent_name}-${index}`}>
              <strong>{item.parent_name}</strong>
              <span className="lib-comment-meta">
                {starWords(item.stars)}
                {day ? ` · ${day}` : ""}
              </span>
              {item.comment ? <p>{item.comment}</p> : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function LessonRow({ lesson, open, onToggle }: { lesson: LibraryLesson; open: boolean; onToggle: () => void }) {
  return (
    <div className="lib-lesson">
      <button type="button" className="lib-lesson-head" aria-expanded={open} onClick={onToggle}>
        <strong>{lesson.title || "Lesson"}</strong>
        <span>{lessonMeta(lesson.lesson_type, lesson.activities.length)}</span>
      </button>
      {open ? (
        <ol className="lib-activities">
          {lesson.activities.map((activity, index) => (
            <li key={activity.id || index}>
              <span className="lib-num">{index + 1}</span>
              <span className="lib-kind">{activityLabel(activity.type, activity.title)}</span>
            </li>
          ))}
        </ol>
      ) : null}
    </div>
  );
}
