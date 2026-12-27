/** A run left marked running after the web process died has no worker until it is started again. */

export function runningRunIds(runs: unknown): string[] {
  if (!Array.isArray(runs)) return [];
  const ids: string[] = [];
  for (const run of runs) {
    if (!run || typeof run !== "object") continue;
    const row = run as { id?: unknown; status?: unknown };
    if (row.status === "running" && typeof row.id === "string" && row.id) ids.push(row.id);
  }
  return ids;
}
