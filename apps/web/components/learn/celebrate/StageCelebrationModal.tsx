"use client";

import { useEffect, useState } from "react";

import { ConfettiBurst } from "@/components/learn/art/ConfettiBurst";
import { KinderMascot } from "@/components/learn/art/KinderCharacters";
import {
  CheckBadgeIcon,
  ChestIcon,
  CrownIcon,
  FlameIcon,
  SilverMedalIcon,
  SparkIcon,
  StarIcon,
  TargetIcon,
} from "@/components/learn/art/KinderIcons";
import { SkillEndCardView } from "@/components/learn/SkillEndCard";
import { SkillRadar } from "@/components/progress/SkillRadar";
import { api } from "@/lib/api";
import type { SkillRadarPayload } from "@/lib/graph2";
import type { KcTutorSession } from "@/lib/kc";
import { playCelebration, playTap } from "@/lib/learn-sound";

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
    playCelebration();
  }, []);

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
        {beat === 1 ? <ConfettiBurst active count={30} /> : null}
        <header>
          <div className="dfa-dialog-title-with-mascot">
            <KinderMascot
              size={66}
              mood="celebrating"
              prop={isGold ? "crown" : "star"}
              interactive
            />
            <div>
              <p className="eyebrow dfa-inline-eyebrow">
                {isGold ? <CrownIcon size={16} /> : <SilverMedalIcon size={16} />}
                <span>
                  Beat {beat} of 3 · {isGold ? "Gold Crown Mastered!" : "Stage Completed!"}
                </span>
              </p>
              <h2 id="dfa-celebrate-title">{session.title}</h2>
            </div>
          </div>
          <button type="button" className="learn-btn ghost" onClick={onClose}>
            Review Chat
          </button>
        </header>

        <div className="prompt-body">
          {beat === 1 ? (
            <section className="dfa-celebrate-beat">
              <div className="dfa-rhythm-pills">
                <span className="dfa-stat-chip is-gold">
                  <StarIcon size={17} />
                  <strong>+{starsEarned} Mastery Stars</strong>
                </span>
                {habits ? (
                  <span className="dfa-stat-chip is-gold">
                    <FlameIcon size={17} />
                    <strong>{habits.rhythm_streak_days} Day Rhythm</strong>
                  </span>
                ) : null}
                {habits ? (
                  <span className="dfa-stat-chip is-blue">
                    <SparkIcon size={16} />
                    <strong>{habits.sparks_balance} Sparks</strong>
                  </span>
                ) : null}
              </div>
              <p>{strengthNote}</p>
              {habits ? (
                <div className="dfa-celebrate-habits" aria-label="Updated daily quests">
                  {[habits.quests.bronze, habits.quests.silver, habits.quests.gold].map((q) => (
                    <div key={q.title} className={`dfa-quest-card${q.completed ? " is-complete" : ""}`}>
                      <strong className="dfa-inline-eyebrow">
                        {q.completed ? <CheckBadgeIcon size={16} /> : <TargetIcon size={16} />}
                        <span>{q.title}</span>
                      </strong>
                      <small className="learn-quiet">
                        {q.progress}/{q.target}
                      </small>
                    </div>
                  ))}
                </div>
              ) : null}
              <div className="dfa-chest-maturing-note">
                <ChestIcon size={32} />
                <p className="learn-quiet">
                  An Overnight Memory Chest is maturing for tomorrow morning (6:00 AM) to lock this idea into long-term memory!
                </p>
              </div>
              <div className="learn-actions">
                <span />
                <button
                  type="button"
                  className="learn-btn primary"
                  onClick={() => {
                    playTap();
                    setBeat(2);
                  }}
                >
                  See What You Proved →
                </button>
              </div>
            </section>
          ) : null}

          {beat === 2 ? (
            <section className="dfa-celebrate-beat">
              <SkillEndCardView endCard={session.end_card} />
              {!session.end_card ? <p>{strengthNote}</p> : null}
              <div className="learn-actions">
                <button
                  type="button"
                  className="learn-btn ghost"
                  onClick={() => {
                    playTap();
                    setBeat(1);
                  }}
                >
                  ← Back
                </button>
                <button
                  type="button"
                  className="learn-btn primary"
                  onClick={() => {
                    playTap();
                    setBeat(3);
                  }}
                >
                  Check Thinking Radar →
                </button>
              </div>
            </section>
          ) : null}

          {beat === 3 ? (
            <section className="dfa-celebrate-beat">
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
                  <button
                    type="button"
                    className="learn-btn"
                    onClick={() => {
                      playTap();
                      onOpenNextTopic(nextTopic.id);
                    }}
                  >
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
