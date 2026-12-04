"use client";

import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import type { KcBlockProgress, KcProgress, KcTutorCourse, KcTutorSession } from "@/lib/kc";
import {
  CHALLENGES,
  CHECKINS,
  EXPLAINS,
  LENGTHS,
  MISSES,
  PRAISE,
  SIDES,
  TONES,
  asOverlay,
  blockChanged,
  childChanged,
  childSettings,
  depthNote,
  depthOverrideOn,
  lengthNote,
  nextReplyLine,
  overChanged,
  readBlock,
  readChild,
  readOver,
  retryControl,
  settingsBody,
  showCheckIn,
  showDepth,
  showMiss,
  tryNote,
  withoutChild,
  writeBlock,
  writeChild,
  writeOver,
  type Overlay,
  type TutorConfigSlice,
} from "@/lib/session-levers";
import type { Student } from "@/lib/types";

const CHILD_BASE = {
  response_length: "balanced",
  challenge_appetite: "steady",
  explanation_style: "concrete_examples",
  communication_tone: "warm_and_encouraging",
};

export function SessionPanels({
  progress,
  course,
  session,
  learner,
  tutorConfig,
  onSaved,
}: {
  progress: KcProgress | null;
  course: KcTutorCourse | null;
  session: KcTutorSession | null;
  learner: Student | null;
  tutorConfig?: TutorConfigSlice | null;
  onSaved: () => void;
}) {
  const sessionId = session?.id ?? "";
  const [overlay, setOverlay] = useState<Overlay>(() => asOverlay(session?.session_overlay));
  const [notice, setNotice] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const ticket = useRef(0);
  const confirmed = useRef<Overlay>(overlay);

  useEffect(() => {
    const next = asOverlay(session?.session_overlay);
    confirmed.current = next;
    setOverlay(next);
    setNotice(null);
  }, [sessionId]);

  const topics = (progress?.units ?? []).filter((unit) => !unit.patch);
  const activeId = session?.kc_id ?? "";
  const openTopic = topics.find((unit) => unit.id === activeId) ?? null;
  const description = (progress?.course?.description || progress?.description || course?.description || "").trim();
  const title = course?.title || progress?.title || "This course";
  const done = progress?.completed_count ?? course?.completed_count ?? 0;
  const total = progress?.total_count ?? course?.component_count ?? topics.length;
  const stars = course?.stars ?? progress?.stars ?? 0;
  const blockType = session?.active_block_type || "";
  const timed = (course?.kind || progress?.kind) === "time_boxed";
  const live = session?.status === "in_progress";
  const blocks = session?.block_progress ?? [];
  const step = Math.min((session?.active_block_index ?? session?.step ?? 0) + 1, Math.max(session?.total_blocks || blocks.length || 1, 1));
  const stepTotal = session?.total_blocks || blocks.length || 0;
  const savedChild = {
    response_length: learner?.response_length || learner?.child_profile?.response_length || CHILD_BASE.response_length,
    challenge_appetite: learner?.challenge_appetite || learner?.child_profile?.challenge_appetite || CHILD_BASE.challenge_appetite,
    explanation_style: learner?.explanation_style || learner?.child_profile?.explanation_style || CHILD_BASE.explanation_style,
    communication_tone: learner?.communication_tone || learner?.child_profile?.communication_tone || CHILD_BASE.communication_tone,
  };
  const aim = (openTopic?.description || "").trim();

  async function commit(next: Overlay) {
    if (!session || !live) return;
    const mine = ++ticket.current;
    setOverlay(next);
    setNotice(null);
    try {
      const saved = await api<KcTutorSession>(`/kc/tutor/sessions/${session.id}/overlay`, {
        method: "PUT",
        body: JSON.stringify(next),
      });
      if (mine !== ticket.current) return;
      const clean = asOverlay(saved.session_overlay);
      confirmed.current = clean;
      setOverlay(clean);
    } catch (err) {
      if (mine !== ticket.current) return;
      setOverlay(confirmed.current);
      setNotice(err instanceof Error ? err.message : "Those levers could not be saved.");
    }
  }

  async function saveSettings() {
    if (!learner || !session) return;
    const values = childSettings(overlay, savedChild);
    setSavingSettings(true);
    setNotice(null);
    try {
      await api(`/students/${learner.id}`, {
        method: "PATCH",
        body: JSON.stringify(settingsBody(values)),
      });
      const next = withoutChild(overlay);
      await commit(next);
      onSaved();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "My Settings could not be saved.");
    } finally {
      setSavingSettings(false);
    }
  }

  const depth = Number(readBlock(overlay, tutorConfig, blockType, "explanation_depth") || 1);
  const tries = retryControl(blockType, timed);
  const tryValue = tries
    ? Math.min(tries.max, Math.max(tries.min, Number(readBlock(overlay, tutorConfig, blockType, tries.field) || tries.min)))
    : 1;

  return (
    <div className="learn-session-stack">
      <p className="session-sheet-note">The chat stays under this sheet.</p>
      <article className="session-card" aria-label="This course">
        <p className="session-kicker">This course</p>
        <h2>{title}</h2>
        {description ? (
          <p className="session-clamp" title={description}>
            {description}
          </p>
        ) : null}
        <p className="session-label">What you&apos;ll learn</p>
        {topics.length ? (
          <ol className="session-goals">
            {topics.map((unit, index) => {
              const now = unit.id === activeId;
              const doneTopic = !now && unit.status === "completed";
              return (
                <li key={unit.id} className={now ? "is-now" : undefined}>
                  <span className="num">{index + 1}</span>
                  <span>{unit.title}</span>
                  {now ? <em>Now</em> : doneTopic ? <em>Done</em> : <em />}
                </li>
              );
            })}
          </ol>
        ) : (
          <p className="session-hint">Topic titles show up here from the course.</p>
        )}
        {aim ? (
          <div>
            <p className="session-label">This topic</p>
            <p>{aim}</p>
          </div>
        ) : null}
        <div className="session-stats">
          <span>
            {done} of {total}
            <small>Topics done</small>
          </span>
          <span>
            ★ {stars}
            <small>Stars</small>
          </span>
          {stepTotal > 0 ? (
            <span>
              Step {step} of {stepTotal}
              <small>This topic</small>
            </span>
          ) : null}
        </div>
        {blocks.length ? <BlockDots blocks={blocks} step={step} /> : null}
      </article>
      <article className="session-card" aria-label="Tutor for the next reply">
        <p className="session-kicker">This session</p>
        <h2>Tutor for the next reply</h2>
        <p className="session-next">{live ? nextReplyLine(blockType) : "This session is finished."}</p>
        <Segments
          label="How long"
          hint={lengthNote(blockType, depthOverrideOn(tutorConfig))}
          options={LENGTHS}
          value={readChild(overlay, savedChild.response_length, "response_length")}
          changed={childChanged(overlay, savedChild.response_length, "response_length")}
          disabled={!live}
          onPick={(value) => void commit(writeChild(overlay, savedChild.response_length, "response_length", value))}
        />
        {showDepth(blockType) ? (
          <div className="session-field">
            <div className="session-field-head">
              <span>How deep</span>
              {blockChanged(overlay, tutorConfig, blockType, "explanation_depth") ? (
                <em className="session-changed">Changed</em>
              ) : null}
            </div>
            <div className="session-scale">
              <span>1 Concise</span>
              <span>5 Deep dive</span>
            </div>
            <input
              type="range"
              min={1}
              max={5}
              step={1}
              aria-label="How deep"
              aria-valuemin={1}
              aria-valuemax={5}
              aria-valuenow={depth}
              aria-valuetext={`${depth} of 5`}
              value={depth}
              disabled={!live}
              onChange={(event) => {
                const next = Number(event.target.value);
                if (next === depth) return;
                void commit(writeBlock(overlay, tutorConfig, blockType, "explanation_depth", next));
              }}
            />
            <p>{depthNote(blockType, depth)}</p>
          </div>
        ) : null}
        <Segments
          label="Challenge"
          options={CHALLENGES}
          value={readChild(overlay, savedChild.challenge_appetite, "challenge_appetite")}
          changed={childChanged(overlay, savedChild.challenge_appetite, "challenge_appetite")}
          disabled={!live}
          onPick={(value) => void commit(writeChild(overlay, savedChild.challenge_appetite, "challenge_appetite", value))}
        />
        <Segments
          label="Explain with"
          options={EXPLAINS}
          value={readChild(overlay, savedChild.explanation_style, "explanation_style")}
          changed={childChanged(overlay, savedChild.explanation_style, "explanation_style")}
          disabled={!live}
          onPick={(value) => void commit(writeChild(overlay, savedChild.explanation_style, "explanation_style", value))}
        />
        <Segments
          label="Tone"
          options={TONES}
          value={readChild(overlay, savedChild.communication_tone, "communication_tone")}
          changed={childChanged(overlay, savedChild.communication_tone, "communication_tone")}
          disabled={!live}
          onPick={(value) => void commit(writeChild(overlay, savedChild.communication_tone, "communication_tone", value))}
        />
        <button className="session-save" type="button" disabled={!live || !learner || savingSettings} onClick={() => void saveSettings()}>
          {savingSettings ? "Saving…" : "Save length, challenge, explain-with, and tone to My Settings"}
        </button>
        {showMiss(blockType) ? (
          <Segments
            label="On a miss"
            hint="How the next miss is helped. The reveal itself stays as it is."
            options={MISSES}
            value={readOver(overlay, tutorConfig, "scaffolding_escalation")}
            changed={overChanged(overlay, tutorConfig, "scaffolding_escalation")}
            disabled={!live}
            onPick={(value) => void commit(writeOver(overlay, tutorConfig, "scaffolding_escalation", value))}
          />
        ) : null}
        <Segments
          label="Side questions"
          options={SIDES}
          value={readOver(overlay, tutorConfig, "stay_on_course")}
          changed={overChanged(overlay, tutorConfig, "stay_on_course")}
          disabled={!live}
          onPick={(value) => void commit(writeOver(overlay, tutorConfig, "stay_on_course", value))}
        />
        <Segments
          label="Praise"
          options={PRAISE}
          value={readOver(overlay, tutorConfig, "encouragement_style")}
          changed={overChanged(overlay, tutorConfig, "encouragement_style")}
          disabled={!live}
          onPick={(value) => void commit(writeOver(overlay, tutorConfig, "encouragement_style", value))}
        />
        {tries ? (
          <div className="session-field">
            <div className="session-field-head">
              <span>Tries before the answer</span>
              {!tries.locked && blockChanged(overlay, tutorConfig, blockType, tries.field) ? (
                <em className="session-changed">Changed</em>
              ) : null}
            </div>
            <div className="session-stepper">
              <button
                type="button"
                aria-label="Fewer tries"
                disabled={!live || tries.locked || tryValue <= tries.min}
                onClick={() => void commit(writeBlock(overlay, tutorConfig, blockType, tries.field, tryValue - 1))}
              >
                −
              </button>
              <strong>{tries.locked ? 1 : tryValue}</strong>
              <button
                type="button"
                aria-label="More tries"
                disabled={!live || tries.locked || tryValue >= tries.max}
                onClick={() => void commit(writeBlock(overlay, tutorConfig, blockType, tries.field, tryValue + 1))}
              >
                +
              </button>
            </div>
            <p>{tryNote(tries.min, tries.max, tries.locked)}</p>
          </div>
        ) : null}
        {showCheckIn(blockType) ? (
          <Segments
            label="Check-in"
            hint="How this explanation asks before it finishes. There is no try counter on an explanation."
            options={CHECKINS}
            value={String(readBlock(overlay, tutorConfig, "explanation", "check_in_prompt_style"))}
            changed={blockChanged(overlay, tutorConfig, "explanation", "check_in_prompt_style")}
            disabled={!live}
            onPick={(value) => void commit(writeBlock(overlay, tutorConfig, "explanation", "check_in_prompt_style", value))}
          />
        ) : null}
        {notice ? (
          <div className="banner" role="alert">
            <p>{notice}</p>
          </div>
        ) : null}
        <div className="session-fixed">
          <h3>Stays as it is</h3>
          <ul>
            <li>Yes finishes the part only after the tutor asked to go on, and that close is one sentence.</li>
            <li>A blank reply stays here and says “Say that again?” It does not spend a try.</li>
            <li>A worked example that runs out of tries states the missing step and stops. The solo problem opens on a later turn.</li>
          </ul>
        </div>
      </article>
    </div>
  );
}

function Segments({
  label,
  hint,
  options,
  value,
  changed,
  disabled,
  onPick,
}: {
  label: string;
  hint?: string;
  options: readonly (readonly [string, string])[];
  value: string;
  changed: boolean;
  disabled: boolean;
  onPick: (value: string) => void;
}) {
  return (
    <div className="session-field">
      <div className="session-field-head">
        <span>{label}</span>
        {changed ? <em className="session-changed">Changed</em> : null}
      </div>
      <div className="session-segments" role="group" aria-label={label}>
        {options.map(([id, text]) => (
          <button
            key={id}
            type="button"
            aria-pressed={value === id}
            disabled={disabled}
            onClick={() => {
              if (value === id) return;
              onPick(id);
            }}
          >
            {text}
          </button>
        ))}
      </div>
      {hint ? <p>{hint}</p> : null}
    </div>
  );
}

function BlockDots({ blocks, step }: { blocks: KcBlockProgress[]; step: number }) {
  return (
    <span className="learn-dots" aria-label={`Step ${Math.min(step, blocks.length)} of ${blocks.length}`}>
      {blocks.map((item) => (
        <i key={item.id} className={`is-${item.status}`} />
      ))}
    </span>
  );
}
