/** Start the stored run in this process. The page and the agent call share this. */

import { POST as child } from "@/app/api/kc/harness/child/route";
import { POST as finish } from "@/app/api/kc/harness/finish/route";
import { POST as turn } from "@/app/api/kc/harness/turn/route";
import { POST as answer } from "@/app/api/kc/tutor/answer/route";
import { POST as finishTopic } from "@/app/api/kc/tutor/finish/route";
import { POST as speak } from "@/app/api/kc/tutor/speak/route";
import { api } from "@/lib/api";
import {
  backgroundRunActive,
  beginBackgroundRun,
  clampConcurrency,
  finishBackgroundRun,
  launchBackgroundRun,
  stopBackgroundRun,
} from "@/lib/harness-background";
import { restartableRunIds, startNeedsResume } from "@/lib/harness-resume";
import type { ClaimedChat } from "@/lib/harness-runner";
import { serverTransport } from "@/lib/harness-transport";

type RunBody = { status?: string; plan?: { concurrency?: number } };

const IDLE_WAIT_MS = 2_000;
const IDLE_POLL_MS = 50;

function pause(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function waitUntilIdle(id: string, ms: number): Promise<boolean> {
  const started = Date.now();
  while (backgroundRunActive(id) && Date.now() - started < ms) {
    await pause(IDLE_POLL_MS);
  }
  return !backgroundRunActive(id);
}

function launchStoredLoop(id: string, signal: { aborted: boolean }, run: RunBody): void {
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
}

async function resumeAndLaunch(id: string, signal: { aborted: boolean }): Promise<Response> {
  const run = await api<RunBody>(`/kc/harness/runs/${id}/resume`, { method: "POST" });
  if (run.status === "cancelled" || run.status === "completed") {
    finishBackgroundRun(id, signal);
    return Response.json({ ok: true, running: false, status: run.status });
  }
  launchStoredLoop(id, signal, run);
  return Response.json({ ok: true, running: true, status: run.status || "running" });
}

/** After the old loop leaves, start again so a stalled run is not left without a worker. */
function relaunchWhenIdle(id: string): void {
  void (async () => {
    // A Luna turn can outlast a short wait. Keep going until the old loop actually leaves.
    while (backgroundRunActive(id)) {
      await pause(250);
    }
    await startStoredRun(id);
  })();
}

/** Start the server loop and return. The tab does not have to stay open. */
export async function startStoredRun(id: string): Promise<Response> {
  if (backgroundRunActive(id)) {
    try {
      const current = await api<RunBody>(`/kc/harness/runs/${id}`);
      if (current.status === "cancelled" || current.status === "completed") {
        return Response.json({ ok: true, running: false, status: current.status });
      }
      if (!startNeedsResume(current.status)) {
        return Response.json({ ok: true, running: true, status: current.status || "running" });
      }
      stopBackgroundRun(id);
      const idle = await waitUntilIdle(id, IDLE_WAIT_MS);
      if (!idle) {
        const run = await api<RunBody>(`/kc/harness/runs/${id}/resume`, { method: "POST" });
        relaunchWhenIdle(id);
        return Response.json({ ok: true, running: run.status === "running", status: run.status });
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Could not start the run.";
      return new Response(message, { status: 502 });
    }
  }
  const signal = beginBackgroundRun(id);
  if (!signal) {
    try {
      const run = await api<RunBody>(`/kc/harness/runs/${id}/resume`, { method: "POST" });
      relaunchWhenIdle(id);
      return Response.json({ ok: true, running: run.status === "running", status: run.status });
    } catch (error) {
      const message = error instanceof Error ? error.message : "Could not start the run.";
      return new Response(message, { status: 502 });
    }
  }
  try {
    return await resumeAndLaunch(id, signal);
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
    for (const id of restartableRunIds(runs)) {
      await startStoredRun(id);
    }
  } catch {
    // The API may still be waking. The Runs tab starts the run again when it loads.
  }
}
