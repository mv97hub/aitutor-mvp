"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

import { ParentFrame } from "@/components/parent/ParentFrame";
import { api } from "@/lib/api";
import { CURRICULA } from "@/lib/kc-standards";
import { KC_MODELS, kcModelLabel } from "@/lib/kc-models";
import { DescribeChat } from "@/components/parent/builder/DescribeChat";
import { ParentBuild } from "@/components/parent/builder/ParentBuild";
import { ParentReview } from "@/components/parent/builder/ParentReview";
import { ParentOutline } from "@/components/parent/builder/ParentOutline";
import { modelSaveHeld } from "@/lib/parent-describe";
import { parentCourses, type Parent } from "@/lib/parent";
import {
  ACTIVITY_CHOICES,
  BUILDER_DEPTHS,
  BUILDER_STEPS,
  COURSE_STYLES,
  HIDDEN_ACTIVITY,
  NO_KEY_BANNER,
  PASTE_CHAR_LIMIT,
  READING_LEVELS,
  SYLLABUS_DEPTH,
  builderModelChoice,
  depthLabel,
  modelIsSetUp,
  modelMenuNote,
  openingStep,
  standardLabel,
  stepIndex,
  styleLabel,
  syllabusCount,
  syllabusCountLabel,
  syllabusHasShape,
  thinLessonWarnings,
  type BuilderKeys,
  type BuilderStep,
  type ParentBuilderCourse,
} from "@/lib/parent-builder";
import type { Student } from "@/lib/types";

type Draft = {
  title: string;
  description: string;
  audience: string;
  kind: string;
  minutes: string;
  readingLevel: string;
  depth: string;
  componentCount: string;
  alignSyllabus: boolean;
  standard: string;
  standardName: string;
  startingPoint: string;
  mustCover: string;
  mustAvoid: string;
  mistakes: string;
  interests: string;
  syllabus: string;
  activities: string[];
  step: BuilderStep;
  model: string;
};

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

function draftFrom(course: ParentBuilderCourse, keys: BuilderKeys): Draft {
  const intake = course.intake ?? {};
  const activities = ACTIVITY_CHOICES.map((item) => item.id).filter(
    (id) => course.allowed_block_types.length === 0 || course.allowed_block_types.includes(id),
  );
  const choice = builderModelChoice(course.model, keys);
  return {
    title: course.title,
    description: course.description,
    audience: course.audience,
    kind: course.kind || "mastery",
    minutes: course.minutes ? String(course.minutes) : "",
    readingLevel: text(intake.reading_level) || "age",
    depth: text(intake.depth) || "standard",
    componentCount: intake.component_count == null ? "" : String(intake.component_count),
    alignSyllabus: Boolean(intake.align_syllabus),
    standard: text(intake.standard),
    standardName: text(intake.standard_name),
    startingPoint: text(intake.starting_point),
    mustCover: text(intake.must_cover),
    mustAvoid: text(intake.must_avoid),
    mistakes: text(intake.misconceptions_seen),
    interests: text(intake.interests),
    syllabus: text(intake.source_text),
    activities,
    step: openingStep(course.step),
    model: choice.model ?? course.model,
  };
}

function payload(draft: Draft, intake: Record<string, unknown>) {
  const count = draft.componentCount.trim();
  const minutes = draft.minutes.trim();
  return {
    title: draft.title,
    description: draft.description,
    audience: draft.audience,
    kind: draft.kind,
    minutes: draft.kind === "time_boxed" && minutes ? Number(minutes) : null,
    step: draft.step,
    model: draft.model,
    allowed_block_types: [...draft.activities, HIDDEN_ACTIVITY],
    intake: {
      ...intake,
      reading_level: draft.readingLevel,
      depth: draft.depth,
      component_count: count ? Number(count) : null,
      align_syllabus: draft.alignSyllabus,
      standard: draft.standard,
      standard_name: draft.standardName,
      starting_point: draft.startingPoint,
      must_cover: draft.mustCover,
      must_avoid: draft.mustAvoid,
      misconceptions_seen: draft.mistakes,
      interests: draft.interests,
      source_text: draft.syllabus.slice(0, PASTE_CHAR_LIMIT),
    },
  };
}

/** Describe talks to the model. Shape does not, and the later steps are still placeholders. */
export function ParentBuilder({
  parent,
  learners,
  course,
  keys,
}: {
  parent: Parent;
  learners: Student[];
  course: ParentBuilderCourse;
  keys: BuilderKeys;
}) {
  const [childId, setChildId] = useState<string | null>(learners.length === 1 ? learners[0].id : null);
  const [record, setRecord] = useState(course);
  const [draft, setDraft] = useState(() => draftFrom(course, keys));
  const [saveState, setSaveState] = useState<"saved" | "saving" | "error">("saved");
  const [problem, setProblem] = useState<string | null>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const draftRef = useRef(draft);
  const recordRef = useRef(record);
  const timer = useRef<number | null>(null);
  const dirty = useRef(false);
  const skipSave = useRef(true);
  const firstStep = useRef(true);
  const hold = useRef(false);
  const heldSave = useRef(false);
  const applying = useRef(false);
  const tail = useRef<Promise<void>>(Promise.resolve());
  draftRef.current = draft;
  recordRef.current = record;

  const editable = record.editable;
  const choice = builderModelChoice(draft.model, keys);
  const modelNote = modelMenuNote(course.model, draft.model, keys);
  const anyKey = keys.openai || keys.openrouter;
  const count = syllabusCount(draft.syllabus);
  const pasted = syllabusHasShape(count);
  const warnings = thinLessonWarnings(draft.activities);
  const stepName = BUILDER_STEPS.find((item) => item.id === draft.step)?.label ?? "Describe";

  function savesBlocked() {
    return hold.current || modelSaveHeld(course.id);
  }

  async function commit(describe?: object): Promise<ParentBuilderCourse | null> {
    if (!editable) return null;
    setSaveState("saving");
    try {
      const saved = await api<ParentBuilderCourse>(`/parents/${parent.id}/courses/${course.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          ...payload(draftRef.current, recordRef.current.intake),
          ...(describe ? { describe } : {}),
        }),
      });
      setRecord(saved);
      setSaveState("saved");
      setProblem(null);
      return saved;
    } catch (err) {
      setSaveState("error");
      setProblem(err instanceof Error ? err.message : "The draft could not be saved.");
      return null;
    }
  }

  function persist(next: Draft) {
    if (!editable || savesBlocked()) return;
    const run = tail.current.then(async () => {
      draftRef.current = next;
      await commit();
    });
    tail.current = run.then(
      () => undefined,
      () => undefined,
    );
  }

  async function beginModelWork() {
    hold.current = true;
    if (timer.current) {
      window.clearTimeout(timer.current);
      timer.current = null;
    }
    const pending = dirty.current;
    dirty.current = false;
    await tail.current;
    if (pending) await commit();
  }

  function endModelWork() {
    hold.current = false;
    if (!heldSave.current || savesBlocked()) return;
    heldSave.current = false;
    dirty.current = false;
    void persist(draftRef.current);
  }

  function replaceFromServer(next: ParentBuilderCourse) {
    const drafted = draftFrom(next, keys);
    draftRef.current = drafted;
    recordRef.current = next;
    applying.current = true;
    setRecord(next);
    setDraft(drafted);
  }

  async function refreshRecord(): Promise<ParentBuilderCourse | null> {
    try {
      const saved = await api<ParentBuilderCourse>(`/parents/${parent.id}/courses/${course.id}`);
      recordRef.current = saved;
      setRecord(saved);
      return saved;
    } catch {
      return null;
    }
  }

  useEffect(() => {
    if (!editable) return;
    if (applying.current) {
      applying.current = false;
      return;
    }
    if (savesBlocked()) {
      heldSave.current = true;
      dirty.current = true;
      return;
    }
    if (skipSave.current) {
      skipSave.current = false;
      if (choice.model && choice.model !== course.model) void persist(draftRef.current);
      return;
    }
    dirty.current = true;
    if (timer.current) window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      timer.current = null;
      dirty.current = false;
      void persist(draftRef.current);
    }, 400);
    // The draft is read from a ref when the timer fires.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draft, editable]);

  useEffect(() => {
    return () => {
      if (timer.current) window.clearTimeout(timer.current);
      if (dirty.current) void persist(draftRef.current);
    };
    // Flush a change that has not been saved when the parent leaves.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (firstStep.current) {
      firstStep.current = false;
      return;
    }
    headingRef.current?.focus();
  }, [draft.step]);

  function patch(partial: Partial<Draft>) {
    setDraft((current) => ({ ...current, ...partial }));
  }

  function go(step: BuilderStep) {
    patch({ step });
  }

  function setSyllabus(syllabus: string) {
    const next = syllabusCount(syllabus);
    const shaped = syllabusHasShape(next);
    patch({
      syllabus,
      alignSyllabus: shaped ? draft.alignSyllabus : false,
      depth: shaped ? draft.depth : draft.depth === "curriculum" ? "standard" : draft.depth,
    });
  }

  const saveLabel = !editable ? "" : saveState === "saving" ? "Saving…" : saveState === "error" ? "Not saved" : "All changes saved";
  const summary = `${draft.title || "New course"} · ages ${draft.audience} · ${depthLabel(draft.depth)}`;

  return (
    <ParentFrame
      parentId={parent.id}
      parentName={parent.name}
      studentId={childId}
      learners={learners}
      onStudentChange={setChildId}
      current="courses"
    >
      <div className="parent-work parent-builder">
        <div className="parent-builder-bar">
          <div>
            <p className="parent-links">
              <Link className="learn-text-link" href={parentCourses(parent.id)}>
                ← Courses
              </Link>
            </p>
            <p className="parent-builder-save" role="status">
              {saveLabel}
            </p>
          </div>
          <label className="parent-builder-model">
            <span>AI model</span>
            <select
              aria-label="AI model"
              value={choice.model ?? ""}
              disabled={!editable || !anyKey}
              onChange={(event) => patch({ model: event.target.value })}
            >
              {anyKey ? null : <option value="">Not set up</option>}
              {KC_MODELS.map((id) => {
                const ready = modelIsSetUp(id, keys);
                return (
                  <option key={id} value={id} disabled={!ready}>
                    {kcModelLabel(id)}
                    {ready ? "" : " · Not set up"}
                  </option>
                );
              })}
            </select>
          </label>
        </div>
        {modelNote ? <p className="parent-builder-note">{modelNote}</p> : null}
        {!anyKey ? (
          <div className="banner" role="alert">
            <p>{NO_KEY_BANNER}</p>
          </div>
        ) : null}
        {problem ? (
          <div className="banner" role="alert">
            <p>{problem}</p>
          </div>
        ) : null}
        {!editable ? (
          <p className="parent-builder-done" role="status">
            This course is published and completed.
          </p>
        ) : null}

        <p className="parent-builder-step-now">
          Step {stepIndex(draft.step)} of {BUILDER_STEPS.length}: {stepName}
        </p>
        <ol className="parent-builder-steps" aria-label="Course builder">
          {BUILDER_STEPS.map((item, index) => {
            const on = item.id === draft.step;
            return (
              <li key={item.id} className={on ? "is-on" : undefined}>
                <button type="button" aria-current={on ? "step" : undefined} onClick={() => go(item.id)}>
                  <span>{index + 1}</span>
                  {item.label}
                </button>
              </li>
            );
          })}
        </ol>

        <p className="parent-builder-summary">{summary}</p>
        <div className="parent-builder-grid">
          <div>
            <h1 ref={headingRef} tabIndex={-1}>
              {stepName}
            </h1>
            {draft.step === "describe" ? (
              <DescribeChat
                parentId={parent.id}
                courseId={course.id}
                model={choice.model}
                editable={editable}
                record={record}
                fields={draft}
                childName={learners.find((learner) => learner.id === childId)?.display_name ?? ""}
                childAgeBand={learners.find((learner) => learner.id === childId)?.age_band ?? ""}
                countLabel={syllabusCountLabel(count)}
                pasted={pasted}
                onChange={patch}
                onSyllabus={setSyllabus}
                onCourse={replaceFromServer}
                beginModelWork={beginModelWork}
                endModelWork={endModelWork}
                commit={commit}
                onNext={() => go("shape")}
              />
            ) : null}
            {draft.step === "shape" ? (
              <Shape
                draft={draft}
                pasted={pasted}
                warnings={warnings}
                editable={editable}
                canPlan={Boolean(choice.model)}
                goalsCourse={record.lesson_format !== "blocks"}
                onChange={patch}
                onBack={() => go("describe")}
                onPlan={() => go("outline")}
              />
            ) : null}
            {draft.step === "outline" ? (
              <ParentOutline
                courseId={course.id}
                model={choice.model}
                editable={editable}
                goalsCourse={record.lesson_format !== "blocks"}
                lessons={record.lessons ?? []}
                onBack={() => go("shape")}
                onDescribe={() => go("describe")}
                onBuild={() => go("build")}
                beginModelWork={beginModelWork}
                endModelWork={endModelWork}
              />
            ) : null}
            {draft.step === "build" ? (
              <ParentBuild
                courseId={course.id}
                model={choice.model}
                models={KC_MODELS.filter((id) => modelIsSetUp(id, keys))}
                editable={editable}
                onBack={() => go("outline")}
                beginModelWork={beginModelWork}
                endModelWork={endModelWork}
                onReview={() => go("review")}
              />
            ) : null}
            {draft.step === "review" ? (
              <ParentReview
                courseId={course.id}
                parentId={parent.id}
                parentName={parent.name}
                courseTitle={record.title}
                courseDescription={record.description}
                audience={record.audience}
                minutes={record.minutes}
                similar={record.similar}
                showMaker={record.show_maker}
                published={record.status === "published"}
                publishGaps={record.publish_gaps}
                onPublished={replaceFromServer}
                onRefresh={refreshRecord}
                model={choice.model}
                editable
                onBack={() => go("build")}
                beginModelWork={beginModelWork}
                endModelWork={endModelWork}
                onAllowType={(type) => {
                  const current = draftRef.current.activities;
                  if (current.includes(type)) return;
                  patch({ activities: [...current, type] });
                }}
              />
            ) : null}
          </div>
          <aside className="parent-builder-aside" aria-label="Your course so far">
            <h2>Your course so far</h2>
            <dl>
              <div>
                <dt>Course</dt>
                <dd>{draft.title || "Not named yet"}</dd>
              </div>
              <div>
                <dt>Ages</dt>
                <dd>{draft.audience}</dd>
              </div>
              <div>
                <dt>Goal</dt>
                <dd>{draft.description.trim() || "Not written yet"}</dd>
              </div>
              <div>
                <dt>Depth</dt>
                <dd>{depthLabel(draft.depth)}</dd>
              </div>
              <div>
                <dt>Style</dt>
                <dd>{styleLabel(draft.kind)}</dd>
              </div>
              <div>
                <dt>Syllabus</dt>
                <dd>{pasted ? syllabusCountLabel(count) : "None"}</dd>
              </div>
              <div>
                <dt>Standard</dt>
                <dd>{standardLabel(draft.standard)}</dd>
              </div>
            </dl>
          </aside>
        </div>
      </div>
    </ParentFrame>
  );
}

function Shape({
  draft,
  pasted,
  warnings,
  editable,
  canPlan,
  goalsCourse,
  onChange,
  onBack,
  onPlan,
}: {
  draft: Draft;
  pasted: boolean;
  warnings: string[];
  editable: boolean;
  canPlan: boolean;
  goalsCourse: boolean;
  onChange: (partial: Partial<Draft>) => void;
  onBack: () => void;
  onPlan: () => void;
}) {
  function toggle(id: string) {
    const activities = draft.activities.includes(id)
      ? draft.activities.filter((item) => item !== id)
      : [...draft.activities, id];
    onChange({ activities });
  }

  return (
    <form
      className="parent-builder-form"
      onSubmit={(event) => {
        event.preventDefault();
        if (canPlan) onPlan();
      }}
    >
      <fieldset className="parent-builder-depths" disabled={!editable}>
        <legend>How deep should it go?</legend>
        {BUILDER_DEPTHS.map((item) => (
          <label key={item.id} className={draft.depth === item.id ? "is-on" : undefined}>
            <input
              type="radio"
              name="depth"
              checked={draft.depth === item.id}
              onChange={() => onChange({ depth: item.id, alignSyllabus: false })}
            />
            <strong>{item.label}</strong>
            <span>{item.range}</span>
            <small>{item.detail}</small>
          </label>
        ))}
        {pasted ? (
          <label className={draft.depth === "curriculum" ? "is-on" : undefined}>
            <input
              type="radio"
              name="depth"
              checked={draft.depth === "curriculum"}
              onChange={() => onChange({ depth: SYLLABUS_DEPTH.id, alignSyllabus: true })}
            />
            <strong>{SYLLABUS_DEPTH.label}</strong>
            <span>{SYLLABUS_DEPTH.range}</span>
            <small>{SYLLABUS_DEPTH.detail}</small>
          </label>
        ) : null}
      </fieldset>
      <fieldset className="parent-builder-picks" disabled={!editable}>
        <legend>Reading level</legend>
        {READING_LEVELS.map((item) => (
          <label key={item.id} className={draft.readingLevel === item.id ? "is-on" : undefined}>
            <input
              type="radio"
              name="reading"
              checked={draft.readingLevel === item.id}
              onChange={() => onChange({ readingLevel: item.id })}
            />
            {item.label}
          </label>
        ))}
      </fieldset>
      <fieldset className="parent-builder-picks" disabled={!editable}>
        <legend>Course style</legend>
        {COURSE_STYLES.map((item) => (
          <label key={item.id} className={draft.kind === item.id ? "is-on" : undefined}>
            <input type="radio" name="style" checked={draft.kind === item.id} onChange={() => onChange({ kind: item.id })} />
            {item.label}
          </label>
        ))}
      </fieldset>
      {draft.kind === "time_boxed" ? (
        <label className="learn-field">
          <span>Minutes for the whole course</span>
          <input
            type="number"
            min={1}
            value={draft.minutes}
            disabled={!editable}
            onChange={(event) => onChange({ minutes: event.target.value })}
          />
        </label>
      ) : null}
      <details className="parent-builder-more">
        <summary>More options</summary>
        <div className="parent-builder-form">
          <label className="learn-field">
            <span>What your child already knows</span>
            <input
              value={draft.startingPoint}
              disabled={!editable}
              onChange={(event) => onChange({ startingPoint: event.target.value })}
            />
          </label>
          <label className="learn-field">
            <span>Exact number of lessons</span>
            <input
              type="number"
              min={2}
              max={25}
              placeholder="Leave blank to use the depth above"
              value={draft.componentCount}
              disabled={!editable}
              onChange={(event) => onChange({ componentCount: event.target.value })}
            />
          </label>
          <label className="learn-field">
            <span>Must cover</span>
            <input value={draft.mustCover} disabled={!editable} onChange={(event) => onChange({ mustCover: event.target.value })} />
          </label>
          <label className="learn-field">
            <span>Must avoid</span>
            <input value={draft.mustAvoid} disabled={!editable} onChange={(event) => onChange({ mustAvoid: event.target.value })} />
          </label>
          <label className="learn-field">
            <span>Mistakes you have seen</span>
            <input value={draft.mistakes} disabled={!editable} onChange={(event) => onChange({ mistakes: event.target.value })} />
          </label>
          <label className="learn-field">
            <span>Match a school standard</span>
            <select value={draft.standard} disabled={!editable} onChange={(event) => onChange({ standard: event.target.value })}>
              {CURRICULA.map((item) => (
                <option key={item.id || "none"} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          {draft.standard === "other" ? (
            <label className="learn-field">
              <span>Name of the standard</span>
              <input
                value={draft.standardName}
                disabled={!editable}
                onChange={(event) => onChange({ standardName: event.target.value })}
              />
            </label>
          ) : null}
          {goalsCourse ? null : (
          <div>
            <span className="parent-builder-legend">Activity types the lessons may use</span>
            <div className="parent-builder-chips">
              {ACTIVITY_CHOICES.map((item) => {
                const on = draft.activities.includes(item.id);
                return (
                  <button
                    key={item.id}
                    type="button"
                    className={on ? "is-on" : undefined}
                    aria-pressed={on}
                    disabled={!editable}
                    onClick={() => toggle(item.id)}
                  >
                    {item.label}
                  </button>
                );
              })}
            </div>
            <p className="learn-quiet">
              All on to start. The builder picks from these for each lesson. Reading passage is only used in reading lessons.
            </p>
            {warnings.length > 0 ? (
              <ul className="parent-builder-warnings">
                {warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            ) : null}
          </div>
          )}
        </div>
      </details>
      <div className="parent-courses-actions">
        <button className="learn-btn" type="button" onClick={onBack}>
          ← Back
        </button>
        <button className="learn-btn primary" type="submit" disabled={!editable || !canPlan}>
          Plan my course
        </button>
      </div>
      {!canPlan ? <p className="learn-quiet">Planning stays off until a model is set up. Your draft is still saved.</p> : null}
    </form>
  );
}

