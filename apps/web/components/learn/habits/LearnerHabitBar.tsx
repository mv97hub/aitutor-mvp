"use client";

import { useCallback, useEffect, useState } from "react";

import { ConfettiBurst } from "@/components/learn/art/ConfettiBurst";
import {
  CheckBadgeIcon,
  ChestIcon,
  FamilyIcon,
  FlameIcon,
  QuestTierIcon,
  ShieldIcon,
  SparkIcon,
  TrophyIcon,
  WorkshopIcon,
} from "@/components/learn/art/KinderIcons";
import { api } from "@/lib/api";
import { householdCoopPercent, visibleHabitSurfaces } from "@/lib/learn";
import { playCelebration, playCorrect, playTap } from "@/lib/learn-sound";

type QuestTierItem = {
  tier: "bronze" | "silver" | "gold";
  title: string;
  subtitle: string;
  progress: number;
  target: number;
  completed: boolean;
  sparks: number;
};

type SleepChestItem = {
  id: string;
  course_id: string;
  kc_id: string;
  title: string;
  sparks_reward: number;
  expires_at: string;
};

type WorkshopItem = {
  id: string;
  kind: "shield" | "cosmetic";
  title: string;
  cost: number;
};

type HabitSummary = {
  student_id: string;
  markov_state: string;
  rhythm_streak_days: number;
  longest_streak_days: number;
  total_active_days: number;
  days_1_to_7_clean_mode: boolean;
  freeze_shields: number;
  repair_eligible: boolean;
  sparks_balance: number;
  quests: {
    bronze: QuestTierItem;
    silver: QuestTierItem;
    gold: QuestTierItem;
  };
  daily_workout_complete: boolean;
  ready_sleep_chests: SleepChestItem[];
  unlocked_cosmetics: string[];
  monthly_quest_points: number;
  workshop_catalog: WorkshopItem[];
  household_coop?: {
    enabled: boolean;
    weekly_target: number;
    completed_units: number;
    goal_reached: boolean;
    reward_note: string;
    team_member_count: number;
  } | null;
};

export function LearnerHabitBar({
  studentId,
  variant = "home",
  onCosmeticsChange,
}: {
  studentId: string;
  variant?: "home" | "rail";
  onCosmeticsChange?: (unlocked: string[]) => void;
}) {
  const [summary, setSummary] = useState<HabitSummary | null>(null);
  const [workshopOpen, setWorkshopOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [chestCelebration, setChestCelebration] = useState<number | null>(null);

  const load = useCallback(() => {
    void api<HabitSummary>(`/kc/tutor/learners/${encodeURIComponent(studentId)}/habits`)
      .then((res) => {
        setSummary(res);
        onCosmeticsChange?.(res.unlocked_cosmetics ?? []);
      })
      .catch(() => {});
  }, [onCosmeticsChange, studentId]);

  useEffect(() => {
    load();
  }, [load]);

  if (!summary) return null;
  const vis = visibleHabitSurfaces(summary);
  const questRows = vis.showSilverGoldQuests
    ? [summary.quests.bronze, summary.quests.silver, summary.quests.gold]
    : [summary.quests.bronze];

  async function claimChest(chestId: string) {
    if (busy) return;
    setBusy(true);
    try {
      const res = await api<{ sparks_awarded: number }>(
        `/kc/tutor/learners/${encodeURIComponent(studentId)}/habits/chests/${encodeURIComponent(chestId)}/claim`,
        { method: "POST", body: JSON.stringify({}) },
      );
      playCelebration();
      setChestCelebration(res.sparks_awarded);
      setToast(`Overnight Memory Chest opened! +${res.sparks_awarded} Sparks`);
      window.setTimeout(() => setChestCelebration(null), 2600);
      load();
    } catch {
      // non-blocking
    } finally {
      setBusy(false);
    }
  }

  async function repairRhythm() {
    if (busy) return;
    setBusy(true);
    try {
      const res = await api<{ rhythm_streak_days: number }>(
        `/kc/tutor/learners/${encodeURIComponent(studentId)}/habits/repair`,
        { method: "POST", body: JSON.stringify({}) },
      );
      playCorrect();
      setToast(`Mastery Rhythm restored to ${res.rhythm_streak_days} days!`);
      load();
    } catch {
      // non-blocking
    } finally {
      setBusy(false);
    }
  }

  async function unlockWorkshop(itemId: string) {
    if (busy) return;
    setBusy(true);
    try {
      await api(`/kc/tutor/learners/${encodeURIComponent(studentId)}/habits/workshop/unlock`, {
        method: "POST",
        body: JSON.stringify({ item_id: itemId }),
      });
      playCorrect();
      setToast("Unlocked in Scholar Workshop!");
      load();
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Could not unlock item.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      className={`dfa-habits-bar is-${variant}`}
      aria-label="Daily learning rhythm and quests"
    >
      {toast ? (
        <div className="learn-star-burst dfa-chest-toast" role="status">
          {chestCelebration !== null ? <ConfettiBurst active count={22} /> : null}
          <SparkIcon size={18} />
          <span>{toast}</span>
        </div>
      ) : null}

      <div className="dfa-rhythm-row">
        <div className="dfa-rhythm-pills">
          <span className="dfa-stat-chip is-gold">
            <FlameIcon size={18} />
            <strong>{summary.rhythm_streak_days} Day Rhythm</strong>
          </span>
          <span
            className="dfa-stat-chip is-blue"
            title="Freeze Shields protect your rhythm if you miss a busy day"
          >
            <ShieldIcon size={18} />
            <strong>{summary.freeze_shields}/2 Shields</strong>
          </span>
          <span className="dfa-stat-chip is-gold">
            <SparkIcon size={17} />
            <strong>{summary.sparks_balance} Sparks</strong>
          </span>
          {vis.showMonthlyBadge ? (
            <span className="dfa-stat-chip is-green">
              <TrophyIcon size={17} />
              <strong>Month Quests: {summary.monthly_quest_points}/20</strong>
            </span>
          ) : null}
        </div>

        <div className="dfa-rhythm-actions">
          {vis.showRepairPrompt ? (
            <button
              type="button"
              className="learn-btn primary"
              disabled={busy}
              onClick={() => void repairRhythm()}
            >
              <ShieldIcon size={16} />
              <span>Restore Rhythm (Zero Penalty)</span>
            </button>
          ) : null}
          {vis.showWorkshop ? (
            <button
              type="button"
              className="learn-btn dfa-workshop-trigger"
              onClick={() => {
                playTap();
                setWorkshopOpen(true);
              }}
            >
              <WorkshopIcon size={18} />
              <span>Scholar Workshop</span>
            </button>
          ) : null}
        </div>
      </div>

      {vis.showSleepChest
        ? summary.ready_sleep_chests.map((chest) => (
            <div key={chest.id} className="dfa-chest-banner">
              <div className="dfa-chest-lead">
                <ChestIcon size={44} open={chestCelebration !== null} />
                <div>
                  <p className="eyebrow">Overnight Memory Chest Ready</p>
                  <strong>{chest.title}</strong>
                  <p className="learn-quiet">
                    Sleep locked this idea in — open for +{chest.sparks_reward} Sparks (2x boost)!
                  </p>
                </div>
              </div>
              <button
                type="button"
                className="learn-btn gold"
                disabled={busy}
                onClick={() => void claimChest(chest.id)}
              >
                Open Chest →
              </button>
            </div>
          ))
        : null}

      <div className={`dfa-quests-card-group${variant === "rail" ? " is-stacked" : ""}`}>
        <div className="dfa-quests-grid">
          {questRows.map((quest) => {
            const pct = Math.min(100, Math.round((quest.progress / Math.max(quest.target, 1)) * 100));
            return (
              <article
                key={quest.tier}
                className={`dfa-quest-card${quest.completed ? " is-complete" : ""}`}
              >
                <div className="dfa-quest-head">
                  <span className="dfa-quest-tier">
                    {quest.completed ? (
                      <CheckBadgeIcon size={17} />
                    ) : (
                      <QuestTierIcon tier={quest.tier} size={17} />
                    )}
                    <span className="eyebrow">
                      {quest.tier === "gold"
                        ? "Gold Quest"
                        : quest.tier === "silver"
                          ? "Silver Quest"
                          : "Daily Goal"}
                    </span>
                  </span>
                  <span className="dfa-quest-reward">
                    +{quest.sparks}
                    <SparkIcon size={14} />
                  </span>
                </div>
                <strong>{quest.completed ? `✓ ${quest.title}` : quest.title}</strong>
                <p className="learn-quiet">{quest.subtitle}</p>
                <div className="learn-progress" aria-hidden="true">
                  <span style={{ width: `${pct}%` }} />
                </div>
              </article>
            );
          })}
        </div>
      </div>

      {summary.daily_workout_complete ? (
        <div className="dfa-feedback-sheet" role="status">
          <CheckBadgeIcon size={20} />
          <span>
            <strong>Today&apos;s Brain Workout Complete!</strong> Feel proud to wrap up or explore a bonus stage anytime.
          </span>
        </div>
      ) : null}

      {summary.household_coop && summary.household_coop.enabled ? (
        <article className="dfa-quest-card dfa-coop-card" aria-label="Household Cooperative Quest">
          <div className="dfa-quest-head">
            <span className="dfa-quest-tier">
              <FamilyIcon size={18} />
              <span className="eyebrow">
                Family Team Quest ({summary.household_coop.team_member_count} Explorers Together)
              </span>
            </span>
          </div>
          <strong>
            {summary.household_coop.completed_units} / {summary.household_coop.weekly_target} Weekly Quests Together
          </strong>
          {summary.household_coop.reward_note ? (
            <p className="learn-quiet">Team Goal: {summary.household_coop.reward_note}</p>
          ) : null}
          <div className="learn-progress is-gold" aria-hidden="true">
            <span style={{ width: `${householdCoopPercent(summary.household_coop)}%` }} />
          </div>
        </article>
      ) : null}

      {workshopOpen ? (
        <div className="prompt-backdrop" role="presentation" onMouseDown={() => setWorkshopOpen(false)}>
          <div
            className="prompt-dialog learn-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="dfa-workshop-title"
            onMouseDown={(e) => e.stopPropagation()}
          >
            <header>
              <div>
                <p className="eyebrow dfa-inline-eyebrow">
                  <SparkIcon size={15} />
                  <span>{summary.sparks_balance} Sparks Available</span>
                </p>
                <h2 id="dfa-workshop-title">Scholar Workshop</h2>
                <p>Spend earned Sparks on Freeze Shields or calm trail themes (100% earned by learning).</p>
              </div>
              <button type="button" className="learn-btn ghost" onClick={() => setWorkshopOpen(false)}>
                Close
              </button>
            </header>
            <div className="prompt-body dfa-guidebook-cards">
              {summary.workshop_catalog.map((item) => {
                const owned = item.kind === "cosmetic" && summary.unlocked_cosmetics.includes(item.id);
                const fullShields = item.kind === "shield" && summary.freeze_shields >= 2;
                return (
                  <article key={item.id} className="dfa-guidebook-card dfa-workshop-item">
                    <div>
                      <strong>{item.title}</strong>
                      <p className="learn-quiet">Cost: {item.cost} Sparks</p>
                    </div>
                    <button
                      type="button"
                      className="learn-btn primary"
                      disabled={busy || owned || fullShields || summary.sparks_balance < item.cost}
                      onClick={() => void unlockWorkshop(item.id)}
                    >
                      {owned ? "Unlocked ✓" : fullShields ? "Shields Full (2/2)" : `Unlock (${item.cost})`}
                    </button>
                  </article>
                );
              })}
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
