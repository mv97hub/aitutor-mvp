"use client";

import { useEffect, useState } from "react";

import { SkillEndCardView } from "@/components/learn/SkillEndCard";
import { SkillRadar } from "@/components/progress/SkillRadar";
import { api } from "@/lib/api";
import type { SkillRadarPayload } from "@/lib/graph2";
import type { KcTutorSession } from "@/lib/kc";

type CelebrationHabitSnapshot = {
  rhythm_streak_days: number;
  sparks_balance: number;
  daily_workout_complete: boolean;
  quests: {
    bronze: { title: string; progress: number; target: number; completed: boolean };
    silver: { title: string; progress: number; target: number; completed: boolean };
    gold: { title: string; progress: number; target: number; completed: boolean };
  };
};

export function StageCelebrationModal({
  session,
  starsEarned,
  strengthNote,
  coursePathHref,
  nextTopic,
  courseDone,
  trophyHref,
  onOpenNextTopic,
  onClose,
}: {
  session: KcTutorSession;
  starsEarned: number;
  strengthNote: string;
  coursePathHref?: string;
  nextTopic?: { id: string; title: string } | null;
  courseDone?: boolean;
  trophyHref: string;
  onOpenNextTopic?: (kcId: string) => void;
  onClose: () => void;
}) {
  const [beat, setBeat] = useState<1 | 2 | 3>(1);
  const [radar, setRadar] = useState<SkillRadarPayload | null>(null);
  const [habits, setHabits] = useState<CelebrationHabitSnapshot | null>(null);
  const [judgeStatus, setJudgeStatus] = useState(session.graph2_judge_status || "none");

  useEffect(() => {
    if (!session.student_id) return;
    let cancelled = false;
    void api<SkillRadarPayload>(`/kc/students/${encodeURIComponent(session.student_id)}/radar`)
      .then((res) => {
        if (!cancelled) setRadar(res);
      })
      .catch(() => {});
    void api<CelebrationHabitSnapshot>(`/kc/tutor/learners/${encodeURIComponent(session.student_id)}/habits`)
      .then((res) => {
        if (!cancelled) setHabits(res);
      })
      .catch(() => {});

    if (judgeStatus !== "pending") return;
    const deadline = Date.now() + 6000;
    const interval = window.setInterval(() => {
      if (Date.now() > deadline || cancelled) {
        window.clearInterval(interval);
        return;
      }
      void api<KcTutorSession>(`/kc/tutor/sessions/${encodeURIComponent(session.id)}`)
        .then((fresh) => {
          if (cancelled) return;
          if (fresh.graph2_judge_status && fresh.graph2_judge_status !== "pending") {
            setJudgeStatus(fresh.graph2_judge_status);
            window.clearInterval(interval);
            if (session.student_id) {
              void api<SkillRadarPayload>(`/kc/students/${encodeURIComponent(session.student_id)}/radar`)
                .then((r) => {
                  if (!cancelled) setRadar(r);
                })
                .catch(() => {});
            }
          }
        })
        .catch(() => {});
    }, 1200);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
    };
  }, [judgeStatus, session.id, session.student_id]);

  const isGold = session.verdict === "known";

  return (
    <div className="prompt-backdrop" role="presentation" onMouseDown={onClose}>
      <div
        className="prompt-dialog learn-dialog dfa-celebration-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dfa-celebrate-title"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <header>
          <div>
            <p className="eyebrow">
              Beat {beat} of 3 · {isGold ? "👑 Gold Crown Mastered!" : "🥈 Stage Completed!"}
            </p>
            <h2 id="dfa-celebrate-title">{session.title}</h2>
          </div>
          <button type="button" className="learn-btn ghost" onClick={onClose}>
            Review Chat
          </button>
        </header>

        <div className="prompt-body">
          {beat === 1 ? (
            <section>
              <div className="dfa-rhythm-pills">
                <span className="learn-pill">+{starsEarned} ★ Mastery Stars</span>
                {habits ? <span className="learn-pill">🔥 {habits.rhythm_streak_days} Day Rhythm</span> : null}
                {habits ? <span className="learn-pill">✨ {habits.sparks_balance} Sparks</span> : null}
              </div>
              <p>{strengthNote}</p>
              {habits ? (
                <div className="dfa-celebrate-habits" aria-label="Updated daily quests">
                  {[habits.quests.bronze, habits.quests.silver, habits.quests.gold].map((q) => (
                    <div key={q.title} className={`dfa-quest-card${q.completed ? " is-done" : ""}`}>
                      <strong>
                        {q.completed ? "✅" : "🎯"} {q.title}
                      </strong>
                      <small>
                        {q.progress}/{q.target}
                      </small>
                    </div>
                  ))}
                </div>
              ) : null}
              <p className="learn-quiet">
                🎁 An Overnight Memory Chest is maturing for tomorrow morning (6:00 AM) to lock this idea into long-term memory!
              </p>
              <div className="learn-actions">
                <span />
                <button type="button" className="learn-btn primary" onClick={() => setBeat(2)}>
                  See What You Proved →
                </button>
              </div>
            </section>
          ) : null}

          {beat === 2 ? (
            <section>
              <SkillEndCardView endCard={session.end_card} />
              {!session.end_card ? <p>{strengthNote}</p> : null}
              <div className="learn-actions">
                <button type="button" className="learn-btn ghost" onClick={() => setBeat(1)}>
                  ← Back
                </button>
                <button type="button" className="learn-btn primary" onClick={() => setBeat(3)}>
                  Check Thinking Radar →
                </button>
              </div>
            </section>
          ) : null}

          {beat === 3 ? (
            <section>
              {judgeStatus === "pending" ? (
                <p className="learn-quiet">Updating thinking skill spokes…</p>
              ) : null}
              <SkillRadar radar={radar} heading="Updated Thinking Skills" />
              <div className="learn-actions">
                {coursePathHref ? (
                  <a className="learn-btn primary" href={coursePathHref}>
                    Back to Winding Path →
                  </a>
                ) : null}
                {nextTopic && onOpenNextTopic ? (
                  <button type="button" className="learn-btn" onClick={() => onOpenNextTopic(nextTopic.id)}>
                    Next Stage: {nextTopic.title} →
                  </button>
                ) : courseDone ? (
                  <a className="learn-btn primary" href={trophyHref}>
                    View Course Trophy →
                  </a>
                ) : null}
              </div>
            </section>
          ) : null}
        </div>
      </div>
    </div>
  );
}
