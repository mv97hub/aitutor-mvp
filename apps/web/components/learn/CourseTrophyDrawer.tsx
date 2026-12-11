"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { KinderMascot } from "@/components/learn/art/KinderCharacters";
import { CompassIcon, CrownIcon, StarIcon, TrophyIcon } from "@/components/learn/art/KinderIcons";
import { SkillRadar } from "@/components/progress/SkillRadar";
import { api } from "@/lib/api";
import type { SkillRadarPayload } from "@/lib/graph2";
import type { KcTutorCourse } from "@/lib/kc";
import { blindExamHref } from "@/lib/learn";

type CourseExamSummary = {
  pre_attempt?: { raw_score?: number | null } | null;
  post_attempt?: { raw_score?: number | null; hake_g?: number | null } | null;
  latest_hake_g?: number | null;
};

export function CourseTrophyDrawer({
  studentId,
  studentName,
  courses,
  selectedCourseId,
  basePath = "/learn",
  onSelectCourse,
  onClose,
}: {
  studentId: string;
  studentName: string;
  courses: KcTutorCourse[];
  selectedCourseId: string | null;
  basePath?: string;
  onSelectCourse: (courseId: string) => void;
  onClose: () => void;
}) {
  const startedCourses = courses.filter((course) => course.started || course.course_complete);
  const visibleCourses = startedCourses.length > 0 ? startedCourses : courses.slice(0, 6);
  const activeCourse =
    visibleCourses.find((course) => course.id === selectedCourseId) ??
    visibleCourses.find((course) => course.course_complete) ??
    visibleCourses[0] ??
    null;

  const [radar, setRadar] = useState<SkillRadarPayload | null>(null);
  const [examSummary, setExamSummary] = useState<CourseExamSummary | null>(null);

  useEffect(() => {
    let cancelled = false;
    void api<SkillRadarPayload>(`/kc/students/${encodeURIComponent(studentId)}/radar`)
      .then((res) => {
        if (!cancelled) setRadar(res);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [studentId]);

  useEffect(() => {
    if (!activeCourse) {
      setExamSummary(null);
      return;
    }
    let cancelled = false;
    void api<CourseExamSummary>(
      `/kc/tutor/courses/${encodeURIComponent(activeCourse.id)}/exam?student_id=${encodeURIComponent(studentId)}`,
    )
      .then((res) => {
        if (!cancelled) setExamSummary(res);
      })
      .catch(() => {
        if (!cancelled) setExamSummary(null);
      });
    return () => {
      cancelled = true;
    };
  }, [activeCourse, studentId]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const hakeG = examSummary?.latest_hake_g ?? examSummary?.post_attempt?.hake_g ?? null;

  return (
    <div className="prompt-backdrop" role="presentation" onMouseDown={onClose}>
      <aside
        className="prompt-dialog learn-dialog dfa-trophy-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dfa-trophy-drawer-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <div className="dfa-dialog-title-with-mascot">
            <KinderMascot size={56} mood="celebrating" prop="crown" />
            <div>
              <p className="eyebrow">My Skills &amp; Trophies</p>
              <h2 id="dfa-trophy-drawer-title">{studentName}&apos;s Mastery Showcase</h2>
            </div>
          </div>
          <button type="button" className="learn-btn ghost" onClick={onClose}>
            Close
          </button>
        </header>

        <div className="prompt-body">
          <SkillRadar radar={radar} heading="Durable Thinking Skills" />

          {visibleCourses.length > 0 ? (
            <section className="dfa-trophy-course-section" aria-label="Course trophies and blind challenges">
              <div className="dfa-trophy-course-tabs">
                {visibleCourses.map((course) => {
                  const selected = activeCourse?.id === course.id;
                  return (
                    <button
                      key={course.id}
                      type="button"
                      className={`learn-btn${selected ? " primary" : " ghost"}`}
                      onClick={() => onSelectCourse(course.id)}
                    >
                      {course.course_complete ? <TrophyIcon size={16} /> : <CompassIcon size={16} />}
                      <span>{course.title}</span>
                    </button>
                  );
                })}
              </div>

              {activeCourse ? (
                <article className="learn-course-card dfa-trophy-card">
                  <p className="eyebrow">
                    {activeCourse.course_complete ? "Course Trophy Unlocked" : "Course Journey"}
                  </p>
                  <h3>{activeCourse.title}</h3>
                  <p className="learn-meta dfa-inline-eyebrow">
                    <StarIcon size={15} />
                    <span>{activeCourse.stars ?? 0} Stars ·</span>
                    <CrownIcon size={15} />
                    <span>
                      {activeCourse.crown_topic_count ?? 0} Gold Crowns · {activeCourse.completed_count ?? 0} of{" "}
                      {activeCourse.component_count ?? 0} Stages Complete
                    </span>
                  </p>
                  {hakeG !== null ? (
                    <p className="learn-pill">
                      Verified Learning Gain: g = {hakeG >= 0 ? `+${hakeG.toFixed(2)}` : hakeG.toFixed(2)}
                    </p>
                  ) : null}
                  {activeCourse.accomplishments_preview?.length ? (
                    <ul className="dfa-trophy-accomplishments">
                      {activeCourse.accomplishments_preview.slice(0, 3).map((item, idx) => (
                        <li key={`${item.component_code}-${idx}`}>
                          <strong>{item.component_title}:</strong> {item.summary}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                  <div className="learn-actions">
                    <Link
                      href={blindExamHref(basePath, studentId, activeCourse.id, "pre")}
                      className="learn-btn"
                      onClick={onClose}
                    >
                      Optional Baseline Check
                    </Link>
                    <Link
                      href={blindExamHref(basePath, studentId, activeCourse.id, "post")}
                      className="learn-btn primary"
                      onClick={onClose}
                    >
                      Final Mastery Challenge →
                    </Link>
                  </div>
                </article>
              ) : null}
            </section>
          ) : null}
        </div>
      </aside>
    </div>
  );
}
