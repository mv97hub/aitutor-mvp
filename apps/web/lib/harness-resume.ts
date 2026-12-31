/** A run left marked running after the web process died has no worker until it is started again. */

export function runningRunIds(runs: unknown): string[] {
  return restartableRunIds(runs, ["running"]);
}

/** A start must resume these, even when this process still holds a loop. */
export function startNeedsResume(status: unknown): boolean {
  return status === "stalled" || status === "paused" || status === "queued";
}

/** Running and stalled runs both need a worker after a restart or a silent loop. */
export function restartableRunIds(runs: unknown, statuses: readonly string[] = ["running", "stalled"]): string[] {
  if (!Array.isArray(runs)) return [];
  const ids: string[] = [];
  for (const run of runs) {
    if (!run || typeof run !== "object") continue;
    const row = run as { id?: unknown; status?: unknown };
    if (typeof row.status === "string" && statuses.includes(row.status) && typeof row.id === "string" && row.id) {
      ids.push(row.id);
    }
  }
  return ids;
}
