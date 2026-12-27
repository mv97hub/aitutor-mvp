/** Start the stored run in this process. The page and the agent call share this. */

import { POST as child } from "@/app/api/kc/harness/child/route";
import { POST as finish } from "@/app/api/kc/harness/finish/route";
import { POST as turn } from "@/app/api/kc/harness/turn/route";
import { POST as answer } from "@/app/api/kc/tutor/answer/route";
import { POST as finishTopic } from "@/app/api/kc/tutor/finish/route";
import { POST as speak } from "@/app/api/kc/tutor/speak/route";
import { api } from "@/lib/api";
import { beginBackgroundRun, clampConcurrency, finishBackgroundRun, launchBackgroundRun } from "@/lib/harness-background";
import { runningRunIds } from "@/lib/harness-resume";
import type { ClaimedChat } from "@/lib/harness-runner";
import { serverTransport } from "@/lib/harness-transport";

type RunBody = { status?: string; plan?: { concurrency?: number } };

/** Start the server loop and return. The tab does not have to stay open. */
export async function startStoredRun(id: string): Promise<Response> {
  const signal = beginBackgroundRun(id);
  if (!signal) return Response.json({ ok: true, running: true });
  try {
    const run = await api<RunBody>(`/kc/harness/runs/${id}/resume`, { method: "POST" });
    if (run.status === "cancelled" || run.status === "completed") {
      finishBackgroundRun(id, signal);
      return Response.json({ ok: true, running: false, status: run.status });
    }
    launchBackgroundRun({
      runId: id,
      signal,
      concurrency: clampConcurrency(run.plan?.concurrency),
      claim: async () => {
        const claimed = await api<{ chat: ClaimedChat | null }>(`/kc/harness/runs/${id}/claim`, { method: "POST" });
        return claimed.chat;
      },
      transport: serverTransport(id, { speak, answer, child, turn, finish, finishTopic }),
    });
    return Response.json({ ok: true, running: true });
  } catch (error) {
    finishBackgroundRun(id, signal);
    const message = error instanceof Error ? error.message : "Could not start the run.";
    return new Response(message, { status: 502 });
  }
}

/** After a restart or spin-down, a run can stay marked running with no worker in this process. */
export async function resumeRunningHarnessRuns(): Promise<void> {
  try {
    const runs = await api<unknown>("/kc/harness/runs");
    for (const id of runningRunIds(runs)) {
      await startStoredRun(id);
    }
  } catch {
    // The API may still be waking. The Runs tab starts the run again when it loads.
  }
}
