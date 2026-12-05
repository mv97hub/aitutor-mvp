"use client";

import { useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import { householdCoopPercent, visibleHabitSurfaces } from "@/lib/learn";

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
  onCosmeticsChange,
}: {
  studentId: string;
  onCosmeticsChange?: (unlocked: string[]) => void;
}) {
  const [summary, setSummary] = useState<HabitSummary | null>(null);
  const [workshopOpen, setWorkshopOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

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
      setToast(`🎁 Overnight Memory Chest opened! +${res.sparks_awarded} Sparks`);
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
      setToast(`🔥 Mastery Rhythm restored to ${res.rhythm_streak_days} days!`);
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
      setToast("✨ Unlocked in Scholar Workshop!");
      load();
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Could not unlock item.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="dfa-habits-bar" aria-label="Daily learning rhythm and quests">
      {toast ? (
        <p className="learn-star-burst" role="status">
          {toast}
        </p>
      ) : null}

      <div className="dfa-rhythm-row">
        <div className="dfa-rhythm-pills">
          <span className="learn-pill">
            🔥 {summary.rhythm_streak_days} Day Rhythm
          </span>
          <span className="learn-pill" title="Freeze Shields protect your rhythm if you miss a busy day">
            🛡️ {summary.freeze_shields}/2 Shields
          </span>
          <span className="learn-pill">✨ {summary.sparks_balance} Sparks</span>
          {vis.showMonthlyBadge ? (
            <span className="learn-pill">🏅 Month Quests: {summary.monthly_quest_points}/20</span>
          ) : null}
        </div>

        <div className="dfa-rhythm-pills">
          {vis.showRepairPrompt ? (
            <button type="button" className="learn-btn primary" disabled={busy} onClick={() => void repairRhythm()}>
              🤝 Restore Rhythm (Zero Penalty)
            </button>
          ) : null}
          {vis.showWorkshop ? (
            <button type="button" className="learn-btn" onClick={() => setWorkshopOpen(true)}>
              🎨 Scholar Workshop
            </button>
          ) : null}
        </div>
      </div>

      {vis.showSleepChest
        ? summary.ready_sleep_chests.map((chest) => (
            <div key={chest.id} className="dfa-chest-banner">
              <div>
                <strong>🌅 Overnight Memory Chest Ready · {chest.title}</strong>
                <p className="learn-quiet">Sleep locked this idea in — open for +{chest.sparks_reward} Sparks (2x boost)!</p>
              </div>
              <button type="button" className="learn-btn primary" disabled={busy} onClick={() => void claimChest(chest.id)}>
                Open Chest →
              </button>
            </div>
          ))
        : null}

      <div className="dfa-quests-grid">
        {questRows.map((quest) => {
          const pct = Math.min(100, Math.round((quest.progress / Math.max(quest.target, 1)) * 100));
          return (
            <article key={quest.tier} className={`dfa-quest-card${quest.completed ? " is-complete" : ""}`}>
              <p className="eyebrow">
                {quest.tier === "gold" ? "🥇 Gold Quest" : quest.tier === "silver" ? "🥈 Silver Quest" : "🥉 Daily Goal"}{" "}
                · +{quest.sparks} ✨
              </p>
              <strong>{quest.completed ? `✓ ${quest.title}` : quest.title}</strong>
              <p className="learn-quiet">{quest.subtitle}</p>
              <div className="learn-progress" aria-hidden="true">
                <span style={{ width: `${pct}%` }} />
              </div>
            </article>
          );
        })}
      </div>

      {summary.daily_workout_complete ? (
        <div className="dfa-feedback-sheet" role="status">
          <span>🎉 <strong>Today&apos;s Brain Workout Complete!</strong> Feel proud to wrap up or explore a bonus stage anytime.</span>
        </div>
      ) : null}

      {summary.household_coop && summary.household_coop.enabled ? (
        <article className="dfa-quest-card" aria-label="Household Cooperative Quest">
          <p className="eyebrow">🏡 Family Team Quest ({summary.household_coop.team_member_count} Explorers Together)</p>
          <strong>
            {summary.household_coop.completed_units} / {summary.household_coop.weekly_target} Weekly Quests Together
          </strong>
          {summary.household_coop.reward_note ? <p className="learn-quiet">Team Goal: {summary.household_coop.reward_note}</p> : null}
          <div className="learn-progress" aria-hidden="true">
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
                <p className="eyebrow">✨ {summary.sparks_balance} Sparks Available</p>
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
                  <article key={item.id} className="dfa-guidebook-card">
                    <strong>{item.title}</strong>
                    <p className="learn-quiet">Cost: {item.cost} ✨ Sparks</p>
                    <button
                      type="button"
                      className="learn-btn primary"
                      disabled={busy || owned || fullShields || summary.sparks_balance < item.cost}
                      onClick={() => void unlockWorkshop(item.id)}
                    >
                      {owned ? "Unlocked ✓" : fullShields ? "Shields Full (2/2)" : `Unlock (${item.cost} ✨)`}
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
