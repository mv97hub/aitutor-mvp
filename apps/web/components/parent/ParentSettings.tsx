"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { ChildMark } from "@/components/learn/ChildFields";
import { LearnerNotes } from "@/components/learn/LearnerNotes";
import { ParentFrame } from "@/components/parent/ParentFrame";
import { api } from "@/lib/api";
import { KC_MODEL_OPTIONS, kcModel } from "@/lib/kc-models";
import { gradePill } from "@/lib/learn";
import { parentHome, toggledIds, type Parent } from "@/lib/parent";
import type { SpeechMode, Student } from "@/lib/types";

const SPEECH_MODE_OPTIONS: ReadonlyArray<{ value: SpeechMode; label: string }> = [
  { value: "two_way", label: "Two-Way Voice" },
  { value: "listen_only", label: "Read-Aloud Only" },
  { value: "off", label: "Off" },
];

function normalizeSpeechMode(raw: string | undefined | null): SpeechMode {
  if (raw === "listen_only" || raw === "off") return raw;
  return "two_way";
}

export function ParentSettings({
  parent,
  students,
  linked,
  error,
}: {
  parent: Parent;
  students: Student[];
  linked: Student[];
  error: string | null;
}) {
  const router = useRouter();
  const linkedIds = linked.map((student) => student.id);
  const [picked, setPicked] = useState<string[]>(linkedIds);
  const [models, setModels] = useState<Record<string, string>>(() =>
    Object.fromEntries(students.map((student) => [student.id, kcModel(student.tutor_model || student.child_profile?.tutor_model)])),
  );
  const [speechModes, setSpeechModes] = useState<Record<string, SpeechMode>>(() =>
    Object.fromEntries(
      students.map((student) => [student.id, normalizeSpeechMode(student.speech_mode || student.child_profile?.speech_mode)]),
    ),
  );
  const [menuChild, setMenuChild] = useState<string | null>(linkedIds.length === 1 ? linkedIds[0] : null);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(error);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    setProblem(null);
    setNotice(null);
    try {
      for (const student of students) {
        const nextModel = kcModel(models[student.id]);
        const currentModel = kcModel(student.tutor_model || student.child_profile?.tutor_model);
        const nextSpeech = normalizeSpeechMode(speechModes[student.id]);
        const currentSpeech = normalizeSpeechMode(student.speech_mode || student.child_profile?.speech_mode);
        if (nextModel === currentModel && nextSpeech === currentSpeech) continue;
        await api<Student>(`/students/${student.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            tutor_model: nextModel,
            speech_mode: nextSpeech,
            child_profile: {
              ...(student.child_profile ?? {}),
              tutor_model: nextModel,
              speech_mode: nextSpeech,
            },
          }),
        });
      }
      await api<Student[]>(`/parents/${parent.id}/students`, {
        method: "PUT",
        body: JSON.stringify({ student_ids: picked }),
      });
      if (picked.length > 0) {
        router.push(parentHome(parent.id));
        router.refresh();
        return;
      }
      setNotice("Saved. No children are linked, so there is nothing to open yet.");
    } catch (err) {
      setProblem(err instanceof Error ? err.message : "Could not save your children.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <ParentFrame
      parentId={parent.id}
      parentName={parent.name}
      studentId={menuChild}
      learners={linked}
      onStudentChange={setMenuChild}
      current="settings"
    >
      <div className="parent-work">
        <p className="parent-links">
          <Link className="learn-text-link" href="/parent">
            Switch parent
          </Link>
        </p>
      {problem ? (
        <div className="banner" role="alert">
          <p>{problem}</p>
        </div>
      ) : null}
      <form className="parent-settings-form" onSubmit={(event) => void save(event)}>
        <section className="learn-section" aria-label="Your children">
          <h2>Your children</h2>
          <p className="learn-quiet">Tick the children you want to follow. You can change this any time.</p>
        </section>
        {students.length === 0 ? <p className="learn-quiet">No children have been added yet.</p> : null}
        <ul className="parent-check-list" aria-label="Children">
          {students.map((student) => {
            const on = picked.includes(student.id);
            return (
              <li key={student.id}>
                <label className={`parent-check${on ? " is-on" : ""}`}>
                  <input
                    type="checkbox"
                    checked={on}
                    disabled={saving}
                    onChange={(event) => setPicked((current) => toggledIds(current, student.id, event.target.checked))}
                  />
                  <ChildMark
                    name={student.display_name}
                    preset={student.child_profile?.avatar_preset}
                    avatarUrl={student.child_profile?.avatar_url}
                    size="md"
                  />
                  <span>
                    <strong>{student.display_name}</strong>
                    <span className="learn-quiet">
                      {gradePill(student.age, student.child_profile?.grade_band || student.grade_band)}
                    </span>
                  </span>
                </label>
                <label className="learn-field">
                  AI Model
                  <select
                    aria-label={`AI Model for ${student.display_name}`}
                    value={models[student.id] ?? kcModel(student.tutor_model || student.child_profile?.tutor_model)}
                    disabled={saving}
                    onChange={(event) =>
                      setModels((current) => ({ ...current, [student.id]: kcModel(event.target.value) }))
                    }
                  >
                    {KC_MODEL_OPTIONS.map(([id, label]) => (
                      <option key={id} value={id}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="learn-field speech-parent-row">
                  <span>Voice &amp; Read-Aloud</span>
                  <div
                    className="speech-mode-segmented"
                    role="group"
                    aria-label={`Voice and Read-Aloud for ${student.display_name}`}
                    data-testid={`parent-speech-mode-${student.id}`}
                  >
                    {SPEECH_MODE_OPTIONS.map((opt) => {
                      const active = (speechModes[student.id] ?? "two_way") === opt.value;
                      return (
                        <button
                          key={opt.value}
                          type="button"
                          className={`speech-mode-option${active ? " is-selected" : ""}`}
                          aria-pressed={active}
                          disabled={saving}
                          onClick={() =>
                            setSpeechModes((current) => ({ ...current, [student.id]: opt.value }))
                          }
                        >
                          {opt.label}
                        </button>
                      );
                    })}
                  </div>
                  <span className="learn-quiet">
                    Web &amp; mobile only. Voice audio is processed in memory and never stored.
                  </span>
                </div>
              </li>
            );
          })}
        </ul>
        {linked.map((student) => (
          <LearnerNotes key={student.id} studentId={student.id} />
        ))}
        <div className="parent-actions">
          <button className="learn-btn primary" type="submit" disabled={saving || students.length === 0}>
            {saving ? "Saving…" : "Save children"}
          </button>
          <span className="learn-quiet" role="status" aria-live="polite">
            {notice ?? `${picked.length} selected`}
          </span>
        </div>
      </form>
      </div>
    </ParentFrame>
  );
}
