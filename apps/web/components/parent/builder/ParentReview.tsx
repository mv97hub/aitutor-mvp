"use client";

import { useEffect, useState } from "react";

import { api, apiBase, detailFrom } from "@/lib/api";
import type { KcPipeline } from "@/lib/kc";
import { courseMinutes } from "@/lib/learn";
import { ParentGoalsReview } from "@/components/parent/builder/ParentGoalsReview";
import { KcMapsPanel } from "@/components/KcMapsPanel";
import type { ParentBuilderCourse } from "@/lib/parent-builder";
import { checksPassed, publishGap } from "@/lib/parent-publish";
import { reviewChecks } from "@/lib/parent-review";

type Lesson = {
  id: string;
  code: string;
  title: string;
  learning_spec?: Record<string, unknown>;
};

type CourseBody = {
  components?: Lesson[];
  maps?: { id: string; title: string }[];
  map_outlines?: unknown[];
  pending_map_outline?: unknown;
};

export function ParentReview({
  courseId,
  parentId,
  parentName,
  courseTitle,
  courseDescription,
  audience,
  minutes,
  similar,
  showMaker,
  published,
  publishGaps,
  onPublished,
  onRefresh,
  editable,
  onBack,
}: {
  courseId: string;
  parentId: string;
  parentName: string;
  courseTitle: string;
  courseDescription: string;
  audience: string;
  minutes: number | null;
  similar: { id: string; title: string }[];
  showMaker: boolean;
  published: boolean;
  publishGaps: string[];
  onPublished: (course: ParentBuilderCourse) => void;
  onRefresh: () => Promise<ParentBuilderCourse | null>;
  model: string | null;
  editable: boolean;
  onBack: () => void;
  beginModelWork: () => Promise<void>;
  endModelWork: () => void;
}) {
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [maps, setMaps] = useState<{ id: string; title: string }[]>([]);
  const [mapOutlines, setMapOutlines] = useState<unknown[]>([]);
  const [pendingMapOutline, setPendingMapOutline] = useState<unknown>(null);
  const [checks, setChecks] = useState(() => reviewChecks(null));
  const [openId, setOpenId] = useState("");
  const [error, setError] = useState("");
  const [unitsTotal, setUnitsTotal] = useState(0);
  const [screen, setScreen] = useState<"lessons" | "publish">("lessons");
  const [pubTitle, setPubTitle] = useState(courseTitle);
  const [pubLine, setPubLine] = useState(courseDescription);
  const [pubMaker, setPubMaker] = useState(showMaker);
  const [titleMatches, setTitleMatches] = useState(similar);
  const [gaps, setGaps] = useState(publishGaps);
  const [publishing, setPublishing] = useState(false);
  const [publishError, setPublishError] = useState("");
  const [liveNote, setLiveNote] = useState("");

  async function load() {
    const [course, pipeline] = await Promise.all([
      api<CourseBody>(`/kc/courses/${courseId}`),
      api<KcPipeline>(`/kc/courses/${courseId}/pipeline`),
    ]);
    const rows = course.components ?? [];
    setLessons(rows);
    setMaps(course.maps ?? []);
    setMapOutlines(course.map_outlines ?? []);
    setPendingMapOutline(course.pending_map_outline ?? null);
    setChecks(reviewChecks(pipeline.review?.checks));
    setUnitsTotal(pipeline.units_total ?? 0);
    setOpenId((current) => (current && rows.some((item) => item.id === current) ? current : rows[0]?.id ?? ""));
  }

  useEffect(() => {
    let live = true;
    void load().catch((err: unknown) => {
      if (live) setError(err instanceof Error ? err.message : "The review could not be opened.");
    });
    return () => {
      live = false;
    };
    // Load the lessons and the course checks once.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courseId]);

  const open = lessons.find((item) => item.id === openId) ?? null;

  useEffect(() => {
    if (screen !== "publish") return;
    const handle = window.setTimeout(() => {
      const title = pubTitle.trim();
      if (!title) {
        setTitleMatches([]);
        return;
      }
      void api<{ similar: { id: string; title: string }[] }>(
        `/parents/${parentId}/courses/${courseId}/title-check?title=${encodeURIComponent(title)}`,
      )
        .then((body) => setTitleMatches(body.similar ?? []))
        .catch(() => setTitleMatches(similar));
    }, 300);
    return () => window.clearTimeout(handle);
  }, [screen, pubTitle, parentId, courseId, similar]);

  async function openPublish() {
    setPublishError("");
    const next = await onRefresh().catch(() => null);
    setPubTitle(next?.title ?? courseTitle);
    setPubLine(next?.description ?? courseDescription);
    setPubMaker(next?.show_maker ?? showMaker);
    setGaps(next?.publish_gaps ?? publishGaps);
    setTitleMatches(next?.similar ?? similar);
    setScreen("publish");
  }

  function fixLesson(title: string) {
    const lesson = lessons.find((item) => item.title === title);
    if (lesson) setOpenId(lesson.id);
    setScreen("lessons");
  }

  async function publishCourse() {
    const title = pubTitle.trim();
    if (!title) {
      setPublishError("Name the course.");
      return;
    }
    setPublishing(true);
    setPublishError("");
    try {
      const response = await fetch(`${apiBase()}/parents/${parentId}/courses/${courseId}/publish`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, description: pubLine.trim(), show_maker: pubMaker }),
      });
      const body = (await response.json()) as ParentBuilderCourse & { detail?: unknown };
      if (!response.ok) {
        if (Array.isArray(body.detail)) setGaps(body.detail.filter((item) => typeof item === "string"));
        else setPublishError(detailFrom(body, "This course could not be published."));
        return;
      }
      onPublished(body);
      setGaps(body.publish_gaps ?? []);
      setLiveNote("This course is on the learning page. Every child sees it under Start a new course.");
    } catch (err) {
      setPublishError(err instanceof Error ? err.message : "This course could not be published.");
    } finally {
      setPublishing(false);
    }
  }

  const outcomeCount = lessons.reduce((sum, lesson) => {
    const spec = lesson.learning_spec ?? {};
    const rows = Array.isArray(spec.outcomes) ? spec.outcomes : Array.isArray(spec.items) ? spec.items : [];
    return sum + rows.length;
  }, 0);
  const passedChecks = checksPassed(checks.map((item) => item.sentence));
  const makerLabel = parentName.trim() || "the parent";

  if (screen === "publish") {
    return (
      <div className="parent-publish">
        <section className="parent-publish-form" aria-label="Ready to publish">
          <h2>Ready to publish</h2>
          <p>This is the last step. Publishing puts the course on the learning page.</p>
          <label>
            <span className="parent-review-caption">Course name children see</span>
            <input aria-label="Course name children see" value={pubTitle} onChange={(event) => setPubTitle(event.target.value)} />
          </label>
          <label>
            <span className="parent-review-caption">One line under the name</span>
            <input
              aria-label="One line under the name"
              value={pubLine}
              onChange={(event) => setPubLine(event.target.value)}
            />
          </label>
          <dl className="parent-publish-stats">
            <div>
              <dt>
                {lessons.length === 1 ? "1 lesson" : `${lessons.length} lessons`}
                {unitsTotal > 0 ? ` in ${unitsTotal === 1 ? "1 unit" : `${unitsTotal} units`}` : ""}
              </dt>
            </div>
            <div>
              <dt>{audience} age band</dt>
            </div>
            <div>
              <dt>
                {`${outcomeCount} ${outcomeCount === 1 ? "outcome" : "outcomes"}`}
              </dt>
            </div>
            <div>
              <dt>
                {checks.every((item) => item.sentence.includes("Not checked yet"))
                  ? "Course checks not run yet"
                  : `${passedChecks} of ${checks.length} course checks passed`}
              </dt>
            </div>
          </dl>
          {titleMatches.length > 0 ? (
            <p className="parent-publish-warn" role="status">
              A course named “{titleMatches[0]?.title}” is already on the list. You can still publish this one.
            </p>
          ) : null}
          <fieldset className="parent-publish-who">
            <legend>Who can use it</legend>
            <label className="parent-publish-choice is-on">
              <input type="radio" name="who-can-use" checked readOnly />
              <span>
                <strong>Everyone</strong>
                Every child on Kinder Computers sees it under Start a new course. There are no private courses today.
              </span>
            </label>
            <label className="parent-publish-choice">
              <input type="radio" name="who-can-use" disabled />
              <span>
                <strong>Only my children</strong>
                Not available yet. Courses have no owner or privacy setting today.
              </span>
            </label>
          </fieldset>
          <label className="parent-publish-maker">
            <input type="checkbox" checked={pubMaker} onChange={(event) => setPubMaker(event.target.checked)} />
            Show “Made by {makerLabel}” on the course card
          </label>
          {gaps.length > 0 ? (
            <ul className="parent-publish-gaps">
              {gaps.map((gap) => {
                const item = publishGap(gap);
                return (
                  <li key={gap}>
                    <span>{item.title ? `${item.title}: ${item.sentence}` : item.sentence}</span>
                    {item.title ? (
                      <button className="learn-btn" type="button" onClick={() => fixLesson(item.title)}>
                        Fix this lesson
                      </button>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          ) : null}
          {publishError ? (
            <div className="banner" role="alert">
              <p>{publishError}</p>
            </div>
          ) : null}
          {liveNote ? <p className="learn-quiet">{liveNote}</p> : null}
          <div className="parent-describe-actions">
            <button className="learn-btn" type="button" onClick={() => setScreen("lessons")}>
              ← Back to review
            </button>
            <button className="learn-btn primary" type="button" disabled={publishing || !pubTitle.trim()} onClick={() => void publishCourse()}>
              {published || liveNote ? "Publish again" : "Publish course"}
            </button>
          </div>
        </section>
        <aside className="parent-publish-aside" aria-label="How children will see it">
          <h2>How children will see it</h2>
          <p className="learn-quiet">On the learning page, under Start a new course.</p>
          <article className="learn-course-card parent-publish-preview">
            <p className="learn-card-labels">
              <span className="learn-card-label">New</span>
              {pubMaker ? <span className="learn-card-label is-made">Made by {makerLabel}</span> : null}
            </p>
            <h3>{pubTitle.trim() || "Untitled course"}</h3>
            <p>{pubLine.trim() || "A new set of topics to explore."}</p>
            <p className="learn-meta">
              {lessons.length === 1 ? "1 topic" : `${lessons.length} topics`} · ~{courseMinutes({ minutes, component_count: lessons.length })} min
            </p>
            <button className="learn-btn primary" type="button" disabled>
              Choose tutor & start
            </button>
          </article>
          <p className="parent-publish-after">
            After you publish, a child can start it straight away. You can still edit it. An edit is checked and published
            again in one step, so the course does not drop off the learning page.
          </p>
          <p>
            <a href="/documentation/parent-course-builder">How publishing works</a>
          </p>
        </aside>
      </div>
    );
  }

  return (
    <div className="parent-review">
      <section className="parent-review-checks" aria-label="Course checks">
        <h2>Course checks</h2>
        <ul>
          {checks.map((item) => (
            <li key={item.name}>{item.sentence}</li>
          ))}
        </ul>
      </section>

      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}

      <KcMapsPanel
        course={{ id: courseId, maps, map_outlines: mapOutlines, pending_map_outline: pendingMapOutline }}
        savePath={`/parents/${parentId}/courses/${courseId}/maps`}
        previewPath={`/parents/${parentId}/courses/${courseId}/map-outlines/preview`}
        acceptPath={`/parents/${parentId}/courses/${courseId}/map-outlines/accept`}
        discardPath={`/parents/${parentId}/courses/${courseId}/map-outlines/discard`}
        onSaved={(next) => setMaps(next)}
      />

      {lessons.length === 0 ? <p>The lessons appear here after they are written.</p> : null}

      {lessons.length > 0 ? (
        <ul className="parent-review-lessons">
          {lessons.map((lesson) => (
            <li key={lesson.id}>
              <button
                type="button"
                aria-current={lesson.id === openId ? "true" : undefined}
                onClick={() => setOpenId(lesson.id)}
              >
                <span>{lesson.title || "Lesson"}</span>
                <small>
                  {`${Array.isArray(lesson.learning_spec?.outcomes) ? lesson.learning_spec.outcomes.length : 0} outcomes`}
                </small>
              </button>
            </li>
          ))}
        </ul>
      ) : null}

      {open ? (
        <section className="parent-review-lesson" aria-label={open.title || "Lesson"}>
          <div className="parent-review-activity-head">
            <h2>{open.title || "Lesson"}</h2>
          </div>
          <ParentGoalsReview
            parentId={parentId}
            courseId={courseId}
            lessonId={open.id}
            audience={audience}
            rawSpec={open.learning_spec}
            maps={maps}
            editable={editable}
            onSaved={(spec) =>
              setLessons((current) => current.map((item) => (item.id === open.id ? { ...item, learning_spec: spec } : item)))
            }
          />
        </section>
      ) : null}

      <div className="parent-describe-actions">
        <button className="learn-btn" type="button" onClick={onBack}>
          ← Back
        </button>
        <button className="learn-btn primary" type="button" onClick={() => void openPublish()}>
          {published ? "Publish again" : "Publish"}
        </button>
      </div>
    </div>
  );
}
