/** The build bar. It counts saved pieces of work and never moves backwards. */

export type BuildSnapshot = {
  unitsDone: number;
  unitsTotal: number;
  checked: boolean;
  pushed: boolean;
  lessonsDone: number;
  lessonsTotal: number;
  finalCheck: boolean;
};

export type LessonBuildStatus = "Waiting" | "Writing" | "Ready" | "Running";

function whole(value: number): number {
  if (!Number.isFinite(value) || value <= 0) return 0;
  return Math.floor(value);
}

export function buildPieceCount(snap: BuildSnapshot): { done: number; total: number } {
  const unitsTotal = whole(snap.unitsTotal);
  const lessonsTotal = whole(snap.lessonsTotal);
  const total = unitsTotal + lessonsTotal + 3;
  const done =
    Math.min(whole(snap.unitsDone), unitsTotal) +
    (snap.checked ? 1 : 0) +
    (snap.pushed ? 1 : 0) +
    Math.min(whole(snap.lessonsDone), lessonsTotal) +
    (snap.finalCheck ? 1 : 0);
  return { done, total };
}

/** A fraction from 0 to 1. A later snapshot that reports less work does not lower it. */
export function buildProgress(previous: number, snap: BuildSnapshot): number {
  const { done, total } = buildPieceCount(snap);
  const value = total === 0 ? 0 : done / total;
  const prior = Number.isFinite(previous) ? previous : 0;
  return Math.max(0, Math.min(1, prior), Math.min(1, value));
}

export function buildPercent(value: number): number {
  if (!Number.isFinite(value) || value <= 0) return 0;
  return Math.round(Math.min(1, value) * 100);
}

export function lessonDescriptionStatus(
  unitIndex: number,
  unitsDone: number,
  writingUnit: number | null,
  failedUnit: number | null,
  running = false,
): LessonBuildStatus {
  if (writingUnit === unitIndex) return "Writing";
  if (unitIndex < unitsDone) return "Ready";
  if (running) return "Running";
  if (failedUnit === unitIndex) return "Waiting";
  return "Waiting";
}

/** A time estimate only after two units have finished in this run. */
export function minutesLeft(finishedThisRun: number, elapsedMs: number, remainingUnits: number): string {
  if (finishedThisRun < 2 || remainingUnits <= 0 || elapsedMs < 1000) return "";
  const minutes = Math.max(1, Math.round(((elapsedMs / finishedThisRun) * remainingUnits) / 60000));
  return minutes === 1 ? "about 1 minute left" : `about ${minutes} minutes left`;
}
