"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

import { ParentFrame } from "@/components/parent/ParentFrame";
import { api } from "@/lib/api";
import {
  LIBRARY_AGES,
  finishedLabel,
  libraryApiPath,
  libraryFiltersOn,
  libraryRange,
  ratingLabel,
  type LibraryCourse,
  type LibraryMaker,
  type LibraryPage,
  type LibrarySort,
} from "@/lib/parent-library";
import { parentCourses, parentLibraryCourse, type Parent } from "@/lib/parent";
import type { Student } from "@/lib/types";

/** The catalog of every published course. This page calls no model. */
export function ParentLibrary({
  parent,
  learners,
  initial,
  error,
}: {
  parent: Parent;
  learners: Student[];
  initial: LibraryPage;
  error: string | null;
}) {
  const [childId, setChildId] = useState<string | null>(learners.length === 1 ? learners[0].id : null);
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [audiences, setAudiences] = useState<string[]>([]);
  const [maker, setMaker] = useState<LibraryMaker>("");
  const [sort, setSort] = useState<LibrarySort>("title");
  const [minRating, setMinRating] = useState<0 | 4>(0);
  const [page, setPage] = useState(1);
  const [rows, setRows] = useState<LibraryPage>(initial);
  const [problem, setProblem] = useState<string | null>(error);
  const [loading, setLoading] = useState(false);
  const sawFilters = useRef(false);

  useEffect(() => {
    const trimmed = search.trim();
    const timer = window.setTimeout(() => {
      setQ((current) => {
        if (current === trimmed) return current;
        setPage(1);
        return trimmed;
      });
    }, 250);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    const untouched = !q && audiences.length === 0 && !maker && sort === "title" && minRating === 0 && page === 1;
    if (untouched && !sawFilters.current && !error) return;
    sawFilters.current = true;
    const controller = new AbortController();
    setLoading(true);
    api<LibraryPage>(libraryApiPath(parent.id, { q, audiences, maker, sort, minRating, page }), {
      signal: controller.signal,
    })
      .then((next) => {
        setRows(next);
        setProblem(null);
      })
      .catch((err: unknown) => {
        if (err instanceof Error && err.name === "AbortError") return;
        setProblem(err instanceof Error ? err.message : "The library could not be loaded.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [parent.id, q, audiences, maker, sort, minRating, page, error]);

  function pickAges(band: string | null) {
    setAudiences(band ? (audiences.includes(band) ? audiences.filter((item) => item !== band) : [...audiences, band]) : []);
    setPage(1);
  }

  function pickMaker(next: LibraryMaker) {
    setMaker(next);
    setPage(1);
  }

  function pickSort(next: LibrarySort) {
    setSort(next);
    setPage(1);
  }

  function clearFilters() {
    setSearch("");
    setQ("");
    setAudiences([]);
    setMaker("");
    setSort("title");
    setMinRating(0);
    setPage(1);
  }

  const filters = libraryFiltersOn({ q, audiences, maker, sort, minRating });
  const empty = !problem && rows.total === 0 && !filters;
  const none = !problem && rows.total === 0 && filters;
  const lastPage = Math.max(1, Math.ceil(rows.total / Math.max(rows.page_size, 1)));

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
          <header className="parent-work-head">
            <h1>Course Library</h1>
            <p>Every published course. Choose a row to see its lessons, how parents rated it, and how often children finish it.</p>
          </header>

          {problem ? (
            <div className="banner" role="alert">
              <p>{problem}</p>
            </div>
          ) : null}

          <form
            className="lib-tools"
            role="search"
            onSubmit={(event) => {
              event.preventDefault();
              const trimmed = search.trim();
              if (trimmed !== q) setPage(1);
              setQ(trimmed);
            }}
          >
            <label className="lib-search">
              <span className="lib-label">Search</span>
              <input
                className="lib-input"
                type="search"
                name="library-search"
                value={search}
                placeholder="Search by name, description, or who made it"
                onChange={(event) => setSearch(event.target.value)}
              />
            </label>
          </form>

          <div className="lib-filters" role="group" aria-label="Ages">
            <span className="lib-label">Ages</span>
            <FilterChip on={audiences.length === 0} onClick={() => pickAges(null)}>
              All ages
            </FilterChip>
            {LIBRARY_AGES.map((band) => (
              <FilterChip key={band} on={audiences.includes(band)} onClick={() => pickAges(band)}>
                {band}
              </FilterChip>
            ))}
          </div>

          <div className="lib-filter-row">
            <div className="lib-filters" role="group" aria-label="Made by">
              <span className="lib-label">Made by</span>
              <FilterChip on={maker === ""} onClick={() => pickMaker("")}>
                Anyone
              </FilterChip>
              <FilterChip on={maker === "parents"} onClick={() => pickMaker("parents")}>
                Parents
              </FilterChip>
              <FilterChip on={maker === "kinder"} onClick={() => pickMaker("kinder")}>
                Kinder Computers
              </FilterChip>
            </div>
            <div className="lib-filters" role="group" aria-label="Order">
              <span className="lib-label">Order</span>
              <FilterChip on={sort === "title"} onClick={() => pickSort("title")}>
                A to Z
              </FilterChip>
              <FilterChip on={sort === "newest"} onClick={() => pickSort("newest")}>
                Newest
              </FilterChip>
              <FilterChip on={sort === "finished"} onClick={() => pickSort("finished")}>
                Most often finished
              </FilterChip>
            </div>
            <div className="lib-filters" role="group" aria-label="Rating">
              <span className="lib-label">Rating</span>
              <FilterChip
                on={minRating === 4}
                onClick={() => {
                  setMinRating(minRating === 4 ? 0 : 4);
                  setPage(1);
                }}
              >
                4 and up
              </FilterChip>
            </div>
            {filters && !none ? (
              <button className="learn-btn lib-clear" type="button" onClick={clearFilters}>
                Clear filters
              </button>
            ) : null}
          </div>

          <div className="lib-table-wrap">
            <table className="lib-table" aria-busy={loading}>
              <colgroup>
                <col className="lib-col-course" />
                <col className="lib-col-ages" />
                <col className="lib-col-lessons" />
                <col className="lib-col-maker" />
                <col className="lib-col-rating" />
                <col className="lib-col-finished" />
              </colgroup>
              <thead>
                <tr>
                  <th className={sort === "title" ? "is-sorted" : undefined} aria-sort={sort === "title" ? "ascending" : "none"}>
                    <button type="button" onClick={() => pickSort("title")}>
                      Course
                    </button>
                  </th>
                  <th>Ages</th>
                  <th>Lessons</th>
                  <th>Made by</th>
                  <th
                    className={sort === "rating" ? "is-sorted is-desc" : undefined}
                    aria-sort={sort === "rating" ? "descending" : "none"}
                  >
                    <button type="button" onClick={() => pickSort("rating")}>
                      Rating
                    </button>
                  </th>
                  <th
                    className={sort === "finished" ? "is-sorted is-desc" : undefined}
                    aria-sort={sort === "finished" ? "descending" : "none"}
                  >
                    <button type="button" onClick={() => pickSort("finished")}>
                      Finished
                    </button>
                  </th>
                </tr>
              </thead>
              <tbody>
                {empty ? (
                  <tr className="lib-blank">
                    <td className="is-blank" colSpan={6}>
                      <strong>No published courses yet</strong>
                      <p>A course shows up here after it is published. Drafts stay on Courses.</p>
                      <Link className="learn-btn primary" href={parentCourses(parent.id)}>
                        Build a course
                      </Link>
                    </td>
                  </tr>
                ) : null}
                {none ? (
                  <tr className="lib-blank">
                    <td className="is-blank" colSpan={6}>
                      <strong>Nothing matches</strong>
                      <p>No published course has that name, description, or maker for these filters.</p>
                      <button className="learn-btn" type="button" onClick={clearFilters}>
                        Clear filters
                      </button>
                    </td>
                  </tr>
                ) : null}
                {rows.courses.map((course) => (
                  <CourseRow key={course.id} parentId={parent.id} course={course} />
                ))}
              </tbody>
            </table>
            {rows.total > 0 ? (
              <div className="lib-pager">
                <span>{libraryRange(page, rows.page_size, rows.total)}</span>
                <span className="lib-pages">
                  <button type="button" className={page <= 1 ? "is-off" : ""} disabled={page <= 1} onClick={() => setPage(page - 1)}>
                    Previous
                  </button>
                  <button
                    type="button"
                    className={page >= lastPage ? "is-off" : ""}
                    disabled={page >= lastPage}
                    onClick={() => setPage(page + 1)}
                  >
                    Next
                  </button>
                </span>
              </div>
            ) : null}
          </div>
          <p className="lib-quiet lib-count">{catalogStatus(rows, loading)}</p>
        </div>
      </div>
    </ParentFrame>
  );
}

function catalogStatus(rows: LibraryPage, loading: boolean): string {
  if (loading) return "Loading courses…";
  if (rows.total === 1) return "1 published course";
  if (rows.total > 1) return `${rows.total} published courses`;
  return "";
}

function FilterChip({ on, onClick, children }: { on: boolean; onClick: () => void; children: string }) {
  return (
    <button type="button" className={`lib-chip${on ? " is-on" : ""}`} aria-pressed={on} onClick={onClick}>
      {on ? (
        <span className="lib-check" aria-hidden="true">
          ✓
        </span>
      ) : null}
      {children}
    </button>
  );
}

function CourseRow({ parentId, course }: { parentId: string; course: LibraryCourse }) {
  const href = parentLibraryCourse(parentId, course.id);
  const rating = ratingLabel(course);
  const finished = finishedLabel(course);
  return (
    <tr>
      <td className="is-name" data-label="Course">
        <Link className="lib-title" href={href}>
          {course.title}
        </Link>
        {course.yours ? <span className="lib-yours">Yours</span> : null}
      </td>
      <td className="is-ages" data-label="Ages">
        {course.audience}
      </td>
      <td className="is-lessons" data-label="Lessons">
        {course.lesson_count}
      </td>
      <td className="is-maker" data-label="Made by">
        {course.maker_name}
      </td>
      <td className="is-rating" data-label="Rating">
        {rating.kind === "dash" ? (
          <span className="lib-dash" aria-label="Not yet rated">
            —
          </span>
        ) : (
          <>
            <b>{rating.average}</b> <span className="lib-sub">· {rating.count}</span>
          </>
        )}
      </td>
      <td className="is-done" data-label="Finished">
        {finished.kind === "dash" ? (
          <span className="lib-dash" aria-label={course.starts === 0 ? "No one has started this yet" : undefined}>
            —
          </span>
        ) : (
          finished.text
        )}
      </td>
    </tr>
  );
}
