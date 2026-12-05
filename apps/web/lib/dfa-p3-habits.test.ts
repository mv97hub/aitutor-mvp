import assert from "node:assert/strict";
import test from "node:test";

import * as learnMod from "./learn.ts";

test("DFA-11 & DFA-12: Days 1-7 Clean Mode visibility & Cooperative Household Quest team bar (zero sibling ranking)", () => {
  const api = learnMod as Record<string, unknown>;
  assert.equal(typeof api.visibleHabitSurfaces, "function", "Expected visibleHabitSurfaces helper in lib/learn.ts");
  assert.equal(typeof api.householdCoopPercent, "function", "Expected householdCoopPercent helper in lib/learn.ts");

  const visibleHabitSurfaces = api.visibleHabitSurfaces as (summary: {
    days_1_to_7_clean_mode: boolean;
    ready_sleep_chests?: unknown[];
    repair_eligible?: boolean;
  }) => {
    showBronzeQuest: boolean;
    showSilverGoldQuests: boolean;
    showWorkshop: boolean;
    showMonthlyBadge: boolean;
    showSleepChest: boolean;
    showRepairPrompt: boolean;
  };

  const early = visibleHabitSurfaces({
    days_1_to_7_clean_mode: true,
    ready_sleep_chests: [{ id: "c1" }],
    repair_eligible: false,
  });
  assert.equal(early.showBronzeQuest, true);
  assert.equal(early.showSilverGoldQuests, false);
  assert.equal(early.showWorkshop, false);
  assert.equal(early.showMonthlyBadge, false);
  assert.equal(early.showSleepChest, true);

  const mature = visibleHabitSurfaces({
    days_1_to_7_clean_mode: false,
    ready_sleep_chests: [],
    repair_eligible: true,
  });
  assert.equal(mature.showSilverGoldQuests, true);
  assert.equal(mature.showWorkshop, true);
  assert.equal(mature.showMonthlyBadge, true);
  assert.equal(mature.showRepairPrompt, true);

  const householdCoopPercent = api.householdCoopPercent as (coop: {
    completed_units: number;
    weekly_target: number;
  }) => number;
  assert.equal(householdCoopPercent({ completed_units: 3, weekly_target: 6 }), 50);
  assert.equal(householdCoopPercent({ completed_units: 8, weekly_target: 6 }), 100);
});
