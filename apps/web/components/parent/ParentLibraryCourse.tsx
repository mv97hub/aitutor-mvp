"use client";

import { useState } from "react";
import Link from "next/link";

import { ParentFrame } from "@/components/parent/ParentFrame";
import {
  activityLabel,
  completionCopy,
  lessonMeta,
  makerLine,
  ratingCopy,
  unitHeading,
  type LibraryDetail,
  type LibraryLesson,
} from "@/lib/parent-library";
import { lessonCountLabel, parentBuilder, parentCourseDay, parentLibrary, type Parent } from "@/lib/parent";
import type { Student } from "@/lib/types";

/** A published course, read only. Assign to a child does nothing in this library. */
export function ParentLibraryCourse({
  parent,
  learners,
  course,
}: {
  parent: Parent;
  learners: Student[];
  course: LibraryDetail;
}) {
  const [childId, setChildId] = useState<string | null>(learners.length === 1 ? learners[0].id : null);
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
              <b className={rating.empty ? "lib-dash" : undefined} aria-label={rating.empty ? "Not yet rated" : undefined}>
                {rating.headline}
              </b>
              {rating.detail ? <span>{rating.detail}</span> : null}
            </div>
          </div>

          <div className="lib-detail">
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
            <aside className="lib-side">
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
              <span className="lib-kind">{activityLabel(activity.type)}</span>
            </li>
          ))}
        </ol>
      ) : null}
    </div>
  );
}
