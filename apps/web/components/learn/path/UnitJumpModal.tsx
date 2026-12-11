"use client";

import { useEffect, useState } from "react";

import { KinderMascot } from "@/components/learn/art/KinderCharacters";
import { RocketIcon } from "@/components/learn/art/KinderIcons";
import { api } from "@/lib/api";
import type { KcPlacementProbe } from "@/lib/kc";
import { playCelebration, playTap } from "@/lib/learn-sound";

type UnitJumpStep = {
  status: "in_progress" | "completed";
  unit_index: number;
  unlocked?: boolean;
  probes_used: number;
  max_probes: number;
  step_feedback?: string;
  surmised_count?: number;
  starting_component?: { id: string; code: string; title: string } | null;
  probe: KcPlacementProbe | null;
  message?: string;
};

export function UnitJumpModal({
  studentId,
  courseId,
  unitIndex,
  unitTitle,
  onClose,
  onCompleted,
}: {
  studentId: string;
  courseId: string;
  unitIndex: number;
  unitTitle: string;
  onClose: () => void;
  onCompleted: (kcId: string | null, unlocked: boolean) => void;
}) {
  const [step, setStep] = useState<UnitJumpStep | null>(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setBusy(true);
    void api<UnitJumpStep>(`/kc/tutor/courses/${courseId}/placement/unit/${unitIndex}/start`, {
      method: "POST",
      body: JSON.stringify({ student_id: studentId }),
    })
      .then((res) => {
        if (!cancelled) setStep(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not start jump check.");
      })
      .finally(() => {
        if (!cancelled) setBusy(false);
      });
    return () => {
      cancelled = true;
    };
  }, [courseId, studentId, unitIndex]);

  async function submit(payload: { choice_id?: string; answer?: string; unsure?: boolean }) {
    if (!step?.probe || busy) return;
    playTap();
    setBusy(true);
    setError(null);
    try {
      const res = await api<UnitJumpStep>(`/kc/tutor/courses/${courseId}/placement/unit/${unitIndex}/answer`, {
        method: "POST",
        body: JSON.stringify({
          student_id: studentId,
          kc_id: step.probe.kc_id,
          ...payload,
        }),
      });
      setStep(res);
      setAnswer("");
      if (res.status === "completed" && res.unlocked) {
        playCelebration();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check that answer.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="prompt-backdrop" role="presentation" onMouseDown={onClose}>
      <div
        className="prompt-dialog learn-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dfa-unit-jump-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <div className="dfa-dialog-title-with-mascot">
            <KinderMascot
              size={58}
              mood={step?.status === "completed" && step.unlocked ? "celebrating" : "curious"}
            />
            <div>
              <p className="eyebrow dfa-inline-eyebrow">
                <RocketIcon size={15} />
                <span>Jump Ahead Check</span>
              </p>
              <h2 id="dfa-unit-jump-title">Jump to {unitTitle}?</h2>
            </div>
          </div>
          <button type="button" className="learn-btn ghost" onClick={onClose}>
            Close
          </button>
        </header>

        <div className="prompt-body">
          {error ? (
            <div className="banner" role="alert">
              <p>{error}</p>
            </div>
          ) : null}

          {busy && !step ? <p className="learn-quiet">Preparing quick scenario check…</p> : null}

          {step?.status === "in_progress" && step.probe ? (
            <div className="dfa-jump-probe">
              <p className="learn-pill">
                Question {step.probe.probe_number} of {step.probe.max_probes}
              </p>
              {step.step_feedback ? <p className="learn-quiet">{step.step_feedback}</p> : null}
              <p className="learn-warmup-prompt">{step.probe.prompt}</p>
              {step.probe.input_mode === "choice" && step.probe.choices.length > 0 ? (
                <div className="learn-placement-choices">
                  {step.probe.choices.map((choice) => (
                    <button
                      key={choice.id}
                      type="button"
                      className="learn-placement-choice"
                      disabled={busy}
                      onClick={() => void submit({ choice_id: choice.id })}
                    >
                      {choice.text}
                    </button>
                  ))}
                </div>
              ) : (
                <form
                  className="learn-warmup-form"
                  onSubmit={(event) => {
                    event.preventDefault();
                    if (!answer.trim()) return;
                    void submit({ answer: answer.trim() });
                  }}
                >
                  <input
                    type="text"
                    value={answer}
                    onChange={(event) => setAnswer(event.target.value)}
                    placeholder="Your quick answer…"
                    disabled={busy}
                  />
                  <button type="submit" className="learn-btn primary" disabled={busy || !answer.trim()}>
                    Check
                  </button>
                </form>
              )}
              <button
                type="button"
                className="learn-btn ghost"
                disabled={busy}
                onClick={() => void submit({ unsure: true })}
              >
                {step.probe.unsure_label || "Not sure yet — teach me this!"}
              </button>
            </div>
          ) : null}

          {step?.status === "completed" ? (
            <div className="dfa-jump-complete">
              <p>{step.message}</p>
              <div className="learn-actions">
                <button type="button" className="learn-btn" onClick={onClose}>
                  Back to Path
                </button>
                <button
                  type="button"
                  className="learn-btn primary"
                  onClick={() => {
                    playTap();
                    onCompleted(step.starting_component?.id ?? null, Boolean(step.unlocked));
                  }}
                >
                  {step.unlocked ? "Start Unit Now →" : "Go to Recommended Stage →"}
                </button>
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
