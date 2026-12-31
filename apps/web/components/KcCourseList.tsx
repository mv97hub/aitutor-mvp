"use client";

import { useState } from "react";

import { courseStatus, courseStatusClass } from "@/lib/kc-course-status";
import { filterCoursesByTitle } from "@/lib/kc-studio-layout";

export function KcCourseList({
  courses,
  activeId,
  hrefBase,
  hrefSuffix = "",
  alwaysOpen = false,
  searchable = false,
}: {
  courses: { id: string; title: string; ready: boolean; published_at?: string | null }[];
  activeId: string | null;
  hrefBase: string;
  hrefSuffix?: string;
  alwaysOpen?: boolean;
  searchable?: boolean;
}) {
  const [open, setOpen] = useState(alwaysOpen);
  const [query, setQuery] = useState("");
  const shown = searchable ? filterCoursesByTitle(courses, query) : courses;
  return (
    <>
      {alwaysOpen ? null : (
        <button
          type="button"
          className="studio-courses-toggle"
          aria-expanded={open}
          aria-controls="kc-course-list"
          onClick={() => setOpen((value) => !value)}
        >
          Courses
          <span aria-hidden="true">{open ? "▴" : "▾"}</span>
        </button>
      )}
      {searchable ? (
        <label className="kc-course-search">
          Search
          <input
            aria-label="Search courses"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Course title"
          />
        </label>
      ) : null}
      <ul id="kc-course-list" className={`studio-courses${open || alwaysOpen ? " is-open" : ""}`} aria-label="Courses">
        {courses.length === 0 ? <li className="ds-quiet">No courses yet</li> : null}
        {courses.length > 0 && shown.length === 0 ? <li className="ds-quiet">No matching courses</li> : null}
        {shown.map((item) => {
          const status = courseStatus(item);
          return (
            <li key={item.id}>
              <a className={`ds-row${activeId === item.id ? " is-on" : ""}`} href={`${hrefBase}${item.id}${hrefSuffix}`}>
                <strong>{item.title}</strong>
                <small className={courseStatusClass(status)}>{status}</small>
              </a>
            </li>
          );
        })}
      </ul>
    </>
  );
}
