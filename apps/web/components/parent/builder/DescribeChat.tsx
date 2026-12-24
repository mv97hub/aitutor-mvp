"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

import { PARENT_COURSE_AGES, parentCourses } from "@/lib/parent";
import type { ParentBuilderCourse } from "@/lib/parent-builder";
import { parentModelFailure, providerErrorKind, type ProviderErrorKind } from "@/lib/kc-stage";
import {
  answerParentQuestions,
  audienceFromChild,
  briefIsStale,
  confirmParentStandards,
  describeGreeting,
  describeResume,
  holdModelSave,
  readParentMessage,
  releaseModelSave,
  reloadParentCourse,
  saveDescribeFailure,
  writeParentBrief,
  type DescribeView,
} from "@/lib/parent-describe";

type Fields = {
  title: string;
  description: string;
  audience: string;
  interests: string;
  syllabus: string;
  alignSyllabus: boolean;
  depth: string;
};

type Slot = {
  apply: (course: ParentBuilderCourse) => void;
  done: () => void;
  fail: (error: unknown, understood: boolean) => void;
  busy: (kind: ProviderErrorKind) => void;
};

const slots = new Map<string, Slot>();
const inflight = new Map<string, Promise<void>>();

function share(key: string, run: () => Promise<void>): Promise<void> {
  const existing = inflight.get(key);
  if (existing) return existing;
  const promise = run().finally(() => {
    if (inflight.get(key) === promise) inflight.delete(key);
  });
  inflight.set(key, promise);
  return promise;
}

function carriedCourse(error: unknown): ParentBuilderCourse | null {
  if (!error || typeof error !== "object" || !("course" in error)) return null;
  const course = (error as { course?: unknown }).course;
  if (!course || typeof course !== "object" || !("id" in course)) return null;
  return course as ParentBuilderCourse;
}

export function DescribeChat({
  parentId,
  courseId,
  model,
  editable,
  record,
  fields,
  childName,
  childAgeBand,
  countLabel,
  pasted,
  onChange,
  onSyllabus,
  onCourse,
  beginModelWork,
  endModelWork,
  commit,
  onNext,
}: {
  parentId: string;
  courseId: string;
  model: string | null;
  editable: boolean;
  record: ParentBuilderCourse;
  fields: Fields;
  childName: string;
  childAgeBand: string;
  countLabel: string;
  pasted: boolean;
  onChange: (partial: Partial<Fields>) => void;
  onSyllabus: (value: string) => void;
  onCourse: (course: ParentBuilderCourse) => void;
  beginModelWork: () => Promise<void>;
  endModelWork: () => void;
  commit: (describe?: object) => Promise<ParentBuilderCourse | null>;
  onNext: () => void;
}) {
  const [working, setWorking] = useState<"read" | "brief" | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [forcedForm, setForcedForm] = useState(false);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [message, setMessage] = useState("");
  const [syllabusOpen, setSyllabusOpen] = useState(() => fields.syllabus.trim().length > 0);
  const started = useRef(false);
  const recordRef = useRef(record);
  const fieldsRef = useRef(fields);
  recordRef.current = record;
  fieldsRef.current = fields;

  const savedView = describeResume({
    message: record.describe_message,
    understood: record.describe_understood,
    phase: record.describe_phase,
    brief: record.brief,
    questions: record.questions,
    answers: record.answers,
    pipelineStage: record.pipeline_stage,
    description: fields.description,
    syllabus: fields.syllabus,
  });
  const modelCanOpen = savedView === "questions" || savedView === "standards" || savedView === "ready";
  const view: DescribeView = working
    ? working === "read"
      ? "read"
      : "brief"
    : !model && !modelCanOpen
      ? "form"
      : forcedForm && !modelCanOpen
        ? "form"
        : savedView;

  const ages = audienceFromChild(childAgeBand, fields.audience);
  const fromProfile = ages.fromProfile && ages.audience === fields.audience && Boolean(childName);
  const stale = briefIsStale(record.brief, record.describe_card, {
    title: fields.title,
    goal: fields.description,
    audience: fields.audience,
    interests: fields.interests,
  });
  const locked = !editable || working != null;

  async function finishCard(fresh: ParentBuilderCourse) {
    onCourse(fresh);
    const interests = fresh.intake?.interests;
    const saved = await commit({
      message: fresh.describe_message,
      understood: true,
      phase: "briefing",
      error: "",
      card: {
        title: fresh.title,
        goal: fresh.description,
        audience: fresh.audience,
        interests: typeof interests === "string" ? interests : "",
      },
    });
    if (saved) onCourse(saved);
  }

  async function performRead(text: string) {
    if (!model) return;
    holdModelSave(courseId);
    let understood = Boolean(recordRef.current.describe_understood);
    try {
      await beginModelWork();
      const audience = audienceFromChild(childAgeBand, fieldsRef.current.audience).audience;
      const course = await readParentMessage(
        { parentId, courseId, message: text, model, audience },
        (event) => slots.get(courseId)?.busy(event.kind),
      );
      understood = Boolean(course.describe_understood);
      slots.get(courseId)?.apply(course);
      if (course.describe_understood && !course.brief.trim()) {
        await writeParentBrief(courseId, model, (event) => slots.get(courseId)?.busy(event.kind));
        await finishCard(await reloadParentCourse(parentId, courseId));
      }
    } catch (error) {
      slots.get(courseId)?.fail(error, understood);
    } finally {
      releaseModelSave(courseId);
      endModelWork();
      slots.get(courseId)?.done();
    }
  }

  async function performBrief(options?: { keepFollowUps?: boolean }) {
    if (!model) return;
    holdModelSave(courseId);
    try {
      await beginModelWork();
      const current = recordRef.current;
      if (!options?.keepFollowUps && (current.questions.length > 0 || current.answers.length > 0)) {
        await answerParentQuestions(courseId, [], true);
      }
      await writeParentBrief(courseId, model, (event) => slots.get(courseId)?.busy(event.kind));
      await finishCard(await reloadParentCourse(parentId, courseId));
    } catch (error) {
      slots.get(courseId)?.fail(error, true);
    } finally {
      releaseModelSave(courseId);
      endModelWork();
      slots.get(courseId)?.done();
    }
  }

  useEffect(() => {
    const slot: Slot = {
      apply: (course) => {
        setNote("");
        setForcedForm(false);
        onCourse(course);
      },
      done: () => {
        setBusy(false);
        setWorking(null);
      },
      fail: (error, understood) => {
        setBusy(false);
        setWorking(null);
        const carried = carriedCourse(error);
        const sentence = parentModelFailure(providerErrorKind(error), error);
        if (carried) {
          setNote(carried.describe_error || sentence);
          setForcedForm(true);
          onCourse(carried);
          return;
        }
        setNote(sentence);
        setForcedForm(true);
        void saveDescribeFailure(parentId, courseId, error, understood)
          .then((course) => {
            setNote(course.describe_error || sentence);
            onCourse(course);
          })
          .catch(() => undefined);
      },
      busy: (kind) => {
        if (kind === "busy") setBusy(true);
      },
    };
    slots.set(courseId, slot);
    return () => {
      if (slots.get(courseId) === slot) slots.delete(courseId);
    };
  });

  useEffect(() => {
    if (started.current || !editable || !model) return;
    const opening = describeResume({
      message: record.describe_message,
      understood: record.describe_understood,
      phase: record.describe_phase,
      brief: record.brief,
      questions: record.questions,
      answers: record.answers,
      pipelineStage: record.pipeline_stage,
      description: fields.description,
      syllabus: fields.syllabus,
    });
    if (opening !== "read" && opening !== "brief") return;
    started.current = true;
    setWorking(opening === "read" ? "read" : "brief");
    const key = opening === "read" ? `${courseId}:read` : `${courseId}:brief`;
    void share(key, () => (opening === "read" ? performRead(record.describe_message) : performBrief()));
    // Resume once from the saved course when the page opens.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function startRead(text: string) {
    const cleaned = text.replace(/\s+/g, " ").trim();
    if (!cleaned || !model || working) return;
    setNote("");
    setBusy(false);
    setWorking("read");
    void share(`${courseId}:read:${cleaned}`, () => performRead(cleaned));
  }

  function startBrief() {
    if (!model || working || !fields.title.trim() || !fields.description.trim()) return;
    setNote("");
    setBusy(false);
    setWorking("brief");
    void share(`${courseId}:brief:${fields.title}:${fields.description}`, () => performBrief());
  }

  async function useForm() {
    await beginModelWork();
    try {
      const saved = await commit({
        message: record.describe_message,
        understood: record.describe_understood,
        phase: "form",
        error: "",
        card: record.describe_card,
      });
      if (saved) onCourse(saved);
      setForcedForm(true);
    } finally {
      endModelWork();
    }
  }

  async function submitAnswers(skip: boolean) {
    if (working) return;
    const filled = record.questions
      .map((question) => ({ question, answer: (answers[question] || "").trim() }))
      .filter((item) => item.answer);
    if (!skip && filled.length === 0) {
      setNote("Answer at least one question, or skip them.");
      return;
    }
    setNote("");
    setWorking("brief");
    try {
      await answerParentQuestions(courseId, skip ? [] : filled, skip);
      if (skip) {
        const fresh = await reloadParentCourse(parentId, courseId);
        onCourse(fresh);
        setWorking(null);
        return;
      }
      if (!model) {
        setWorking(null);
        return;
      }
      await share(`${courseId}:brief:answers`, () => performBrief({ keepFollowUps: true }));
    } catch (error) {
      setWorking(null);
      setNote(parentModelFailure(providerErrorKind(error), error));
    }
  }

  async function confirmStandards() {
    if (working) return;
    setNote("");
    try {
      await confirmParentStandards(courseId, record.standards);
      onCourse(await reloadParentCourse(parentId, courseId));
    } catch (error) {
      setNote(error instanceof Error ? error.message : "Those statements could not be saved.");
    }
  }

  async function next() {
    if (view === "questions") {
      try {
        await answerParentQuestions(courseId, [], true);
      } catch (error) {
        setNote(error instanceof Error ? error.message : "Those questions could not be skipped.");
        return;
      }
    }
    onNext();
  }

  const status = busy
    ? "The model is busy. Waiting, then trying again."
    : working === "read"
      ? "Reading what you wrote…"
      : working === "brief"
        ? "Writing the brief…"
        : "";

  return (
    <div className="parent-describe">
      {record.similar.length > 0 ? (
        <div className="parent-describe-similar" role="status">
          <p>A similar course is already on the list. You can keep this draft, or use one of these.</p>
          <ul>
            {record.similar.map((item) => (
              <li key={item.id}>{item.title}</li>
            ))}
          </ul>
          <Link className="learn-text-link" href={parentCourses(parentId)}>
            Use this one
          </Link>
        </div>
      ) : null}

      {status ? (
        <div role="status">
          <p>{status}</p>
          <progress className="parent-describe-progress" aria-label={status} />
        </div>
      ) : null}
      {note ? (
        <div className="banner" role="alert">
          <p>{note}</p>
        </div>
      ) : null}
      {!note && record.describe_error && view === "form" ? (
        <div className="banner" role="alert">
          <p>{record.describe_error}</p>
        </div>
      ) : null}

      {view === "ask" || view === "read" ? (
        <div className="parent-describe-thread">
          <p className="parent-describe-greeting">{describeGreeting(childName)}</p>
          {record.describe_message ? <p className="parent-describe-bubble">{record.describe_message}</p> : null}
          {view === "ask" ? (
            <form
              className="parent-describe-thread"
              onSubmit={(event) => {
                event.preventDefault();
                startRead(message);
              }}
            >
              <label className="learn-field">
                <span>Your note</span>
                <textarea
                  value={message}
                  rows={4}
                  maxLength={4000}
                  disabled={locked}
                  placeholder="Add anything else a sentence can hold."
                  onChange={(event) => setMessage(event.target.value)}
                />
              </label>
              <div className="parent-describe-actions">
                <button className="learn-btn primary" type="submit" disabled={locked || !model || message.trim().length === 0}>
                  Send
                </button>
                <button className="learn-btn" type="button" disabled={locked} onClick={() => void useForm()}>
                  Fill this in myself
                </button>
              </div>
            </form>
          ) : null}
        </div>
      ) : null}

      {view === "brief" || view === "questions" || view === "standards" || view === "ready" ? (
        <CourseCard
          fields={fields}
          fromProfile={fromProfile}
          childName={childName}
          locked={locked}
          onChange={onChange}
        />
      ) : null}

      {record.brief && view !== "ask" && view !== "read" && view !== "form" ? (
        <p className="parent-describe-brief">{record.brief}</p>
      ) : null}

      {view === "questions" ? (
        <form
          className="parent-describe-thread"
          onSubmit={(event) => {
            event.preventDefault();
            void submitAnswers(false);
          }}
        >
          {record.questions.map((question) => (
            <label className="learn-field" key={question}>
              <span className="parent-describe-question">{question}</span>
              <input
                value={answers[question] || ""}
                disabled={locked}
                onChange={(event) => setAnswers((current) => ({ ...current, [question]: event.target.value }))}
              />
            </label>
          ))}
          <div className="parent-describe-actions">
            <button className="learn-btn primary" type="submit" disabled={locked}>
              Answer
            </button>
            <button className="learn-btn" type="button" disabled={locked} onClick={() => void submitAnswers(true)}>
              Skip
            </button>
          </div>
        </form>
      ) : null}

      {view === "standards" ? (
        <div className="parent-describe-thread">
          <p>Check these statements. The outline is not planned in this step.</p>
          {record.standards.length > 0 ? (
            <ul>
              {record.standards.map((item) => (
                <li key={item.code}>
                  <strong>{item.code}</strong> {item.text}
                </li>
              ))}
            </ul>
          ) : (
            <p className="learn-quiet">No statements are stored yet.</p>
          )}
          <button className="learn-btn" type="button" disabled={locked} onClick={() => void confirmStandards()}>
            Use these statements
          </button>
        </div>
      ) : null}

      {view === "form" ? (
        <form
          className="parent-builder-form"
          onSubmit={(event) => {
            event.preventDefault();
            startBrief();
          }}
        >
          {record.describe_message && !record.describe_understood ? (
            <p className="parent-describe-bubble">{record.describe_message}</p>
          ) : null}
          <CourseFields fields={fields} locked={locked} onChange={onChange} />
          <div className="parent-describe-actions">
            {model ? (
              <button
                className="learn-btn"
                type="submit"
                disabled={locked || fields.title.trim().length === 0 || fields.description.trim().length === 0}
              >
                Write the brief
              </button>
            ) : null}
            {record.describe_message && !record.describe_understood && model ? (
              <button className="learn-btn" type="button" disabled={locked} onClick={() => startRead(record.describe_message)}>
                Try again
              </button>
            ) : null}
          </div>
        </form>
      ) : null}

      {stale && view !== "form" ? (
        <div className="parent-describe-stale">
          <p>The brief was written for the earlier wording.</p>
          <button className="learn-btn" type="button" disabled={locked || !model} onClick={startBrief}>
            Update the brief
          </button>
        </div>
      ) : null}

      <details
        className="parent-builder-more"
        open={syllabusOpen}
        onToggle={(event) => setSyllabusOpen(event.currentTarget.open)}
      >
        <summary>Paste a syllabus</summary>
        <div className="parent-builder-form">
          <label className="learn-field">
            <span>Syllabus, if you have one</span>
            <textarea
              value={fields.syllabus}
              rows={6}
              disabled={!editable}
              placeholder={"Unit 1: What a fraction means\n- Parts of a whole\n- Fractions on a number line"}
              onChange={(event) => onSyllabus(event.target.value)}
            />
          </label>
          <p className="learn-quiet" role="status">
            {countLabel} Counted on this page. Nothing is sent to a model.
          </p>
          {pasted ? (
            <fieldset className="parent-builder-choice" disabled={!editable}>
              <legend>How should the syllabus be used?</legend>
              <label>
                <input
                  type="radio"
                  name="syllabus-mode"
                  checked={fields.alignSyllabus}
                  onChange={() => onChange({ alignSyllabus: true, depth: "curriculum" })}
                />
                Follow it exactly. One lesson per topic, in this order.
              </label>
              <label>
                <input
                  type="radio"
                  name="syllabus-mode"
                  checked={!fields.alignSyllabus}
                  onChange={() =>
                    onChange({ alignSyllabus: false, depth: fields.depth === "curriculum" ? "standard" : fields.depth })
                  }
                />
                Use it as a guide. The next step chooses the course length.
              </label>
            </fieldset>
          ) : null}
        </div>
      </details>

      <div className="parent-courses-actions">
        <button className="learn-btn primary" type="button" disabled={!editable || fields.title.trim().length === 0 || working != null} onClick={() => void next()}>
          Next: Shape
        </button>
      </div>
      {view === "questions" ? <p className="learn-quiet">Next skips these questions.</p> : null}
    </div>
  );
}

function CourseCard({
  fields,
  fromProfile,
  childName,
  locked,
  onChange,
}: {
  fields: Fields;
  fromProfile: boolean;
  childName: string;
  locked: boolean;
  onChange: (partial: Partial<Fields>) => void;
}) {
  return (
    <div className="parent-describe-card">
      <label className="learn-field">
        <span>Course</span>
        <input value={fields.title} maxLength={240} disabled={locked} onChange={(event) => onChange({ title: event.target.value })} />
      </label>
      <label className="learn-field">
        <span>For</span>
        <select value={fields.audience} disabled={locked} onChange={(event) => onChange({ audience: event.target.value })}>
          {PARENT_COURSE_AGES.map((band) => (
            <option key={band} value={band}>
              Ages {band}
            </option>
          ))}
        </select>
      </label>
      {fromProfile ? <p className="learn-quiet">Ages {fields.audience}, from {childName}&apos;s profile.</p> : null}
      <label className="learn-field">
        <span>By the end</span>
        <textarea
          value={fields.description}
          maxLength={4000}
          rows={3}
          disabled={locked}
          onChange={(event) => onChange({ description: event.target.value })}
        />
      </label>
      <label className="learn-field">
        <span>Examples from</span>
        <input
          value={fields.interests}
          maxLength={600}
          disabled={locked}
          onChange={(event) => onChange({ interests: event.target.value })}
        />
      </label>
    </div>
  );
}

function CourseFields({
  fields,
  locked,
  onChange,
}: {
  fields: Fields;
  locked: boolean;
  onChange: (partial: Partial<Fields>) => void;
}) {
  return (
    <>
      <label className="learn-field">
        <span>Course name</span>
        <input
          value={fields.title}
          maxLength={240}
          required
          disabled={locked}
          onChange={(event) => onChange({ title: event.target.value })}
        />
      </label>
      <label className="learn-field">
        <span>What should your child be able to do at the end?</span>
        <textarea
          value={fields.description}
          maxLength={4000}
          rows={4}
          disabled={locked}
          placeholder="For example, compare two fractions and add fractions with different denominators."
          onChange={(event) => onChange({ description: event.target.value })}
        />
      </label>
      <label className="learn-field">
        <span>Ages</span>
        <select value={fields.audience} disabled={locked} onChange={(event) => onChange({ audience: event.target.value })}>
          {PARENT_COURSE_AGES.map((band) => (
            <option key={band} value={band}>
              Ages {band}
            </option>
          ))}
        </select>
      </label>
      <label className="learn-field">
        <span>Examples or interests</span>
        <input
          value={fields.interests}
          maxLength={600}
          disabled={locked}
          onChange={(event) => onChange({ interests: event.target.value })}
        />
      </label>
    </>
  );
}
