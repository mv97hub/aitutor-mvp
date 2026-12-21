/**
 * The parent build runs in this server process.
 * Closing the page does not stop it. A restart reads the run from Postgres and continues,
 * and a lesson that is already written is left as it is.
 */

import { ApiError, api } from "@/lib/api";
import type { KcPipeline } from "@/lib/kc";
import { isKcModel, missingKeyMessage, type KcModel } from "@/lib/kc-models";
import { generateStageObject } from "@/lib/kc-stage-model";
import {
  LESSON_TOKEN_LIMIT,
  parentModelFailure,
  providerErrorKind,
  runModelAttempt,
  runStage,
  type StageBundle,
} from "@/lib/kc-stage";
import { writeLessons } from "@/lib/parent-activities";

export type ParentBuildRun = {
  status: string;
  model: string;
  note: string;
  step: string;
  unit: number | null;
  writing: string[];
  finished: string[];
  pending: { id: string; code: string; title: string }[];
  failed_unit: number | null;
  failed_check: boolean;
};

const loops = new Map<string, Promise<void>>();
const restarts = new Map<string, number>();

const KEY_SENTENCE = parentModelFailure("key", new Error("missing api key"));

export function ensureParentBuild(courseId: string, model: string): void {
  if (loops.has(courseId)) return;
  const job = runParentBuild(courseId, model).finally(() => {
    void settle(courseId, model, job);
  });
  loops.set(courseId, job);
}

export async function sweepParentBuilds(): Promise<void> {
  try {
    const body = await api<{ courses: string[] }>("/kc/parent-builds");
    for (const courseId of body.courses) {
      const view = await readRun(courseId);
      if (view.status === "running" && view.model) ensureParentBuild(courseId, view.model);
    }
  } catch {
    /* The API is down, or there is no build to continue. */
  }
}

async function settle(courseId: string, model: string, job: Promise<void>): Promise<void> {
  if (loops.get(courseId) === job) loops.delete(courseId);
  let view: ParentBuildRun;
  try {
    view = await readRun(courseId);
  } catch {
    return;
  }
  if (view.status !== "running" || loops.has(courseId)) {
    restarts.delete(courseId);
    return;
  }
  const count = (restarts.get(courseId) ?? 0) + 1;
  restarts.set(courseId, count);
  if (count > 3) return;
  ensureParentBuild(courseId, view.model || model);
}

async function runParentBuild(courseId: string, model: string): Promise<void> {
  try {
    await work(courseId, model);
  } catch (error) {
    try {
      await stop(courseId, parentModelFailure(providerErrorKind(error), error));
    } catch {
      /* The saved run stays running, and the next sweep continues it. */
    }
  }
}

async function work(courseId: string, model: string): Promise<void> {
  const chosen = usableModel(model);
  if (!chosen) {
    await stop(courseId, KEY_SENTENCE);
    return;
  }
  await api(`/kc/courses/${courseId}/parent-build`, {
    method: "POST",
    body: JSON.stringify({ model: chosen }),
  });
  let view = await readRun(courseId);
  if (view.status !== "running") return;

  let pipeline = await readPipeline(courseId);
  if (!pipeline.approved) {
    await api(`/kc/courses/${courseId}/parent-build/park`, { method: "POST" });
    return;
  }

  while (pipeline.next && (pipeline.next.stage === "unit" || pipeline.next.stage === "review")) {
    view = await readRun(courseId);
    if (view.status !== "running") return;
    const request = pipeline.next;
    await mark(
      courseId,
      request.stage === "review" ? "review" : "unit",
      request.unit,
      [],
    );
    try {
      pipeline = await runStage(
        request,
        {
          bundle: () =>
            api<StageBundle>(`/kc/courses/${courseId}/pipeline/${request.stage}/prompt`, {
              method: "POST",
              body: JSON.stringify({ model: chosen, unit: request.unit }),
            }),
          generate: (input) => generateStageObject(chosen, input),
          store: (result) =>
            api<KcPipeline>(`/kc/courses/${courseId}/pipeline/${request.stage}`, {
              method: "POST",
              body: JSON.stringify({ result, unit: request.unit }),
            }),
          keep: async (part, index) => {
            await api(`/kc/courses/${courseId}/pipeline/${request.stage}/part`, {
              method: "POST",
              body: JSON.stringify({ index, result: part }),
            });
          },
        },
        () => {},
        pipeline.units_total,
      );
    } catch (error) {
      await stop(courseId, parentModelFailure(providerErrorKind(error), error), request.unit);
      return;
    }
  }

  if (pipeline.stage === "draft" && pipeline.draft && !pipeline.pushed) {
    view = await readRun(courseId);
    if (view.status !== "running") return;
    await mark(courseId, "push", null, []);
    try {
      await api(`/kc/courses/${courseId}/push`, {
        method: "POST",
        body: JSON.stringify({ components: pipeline.draft.components }),
      });
    } catch (error) {
      await stop(courseId, parentModelFailure(providerErrorKind(error), error));
      return;
    }
    pipeline = await readPipeline(courseId);
  }

  const held = new Set<string>();
  let retriedHeld = false;
  let lastFailure: unknown = null;
  for (;;) {
    view = await readRun(courseId);
    if (view.status !== "running") return;
    if (!view.pending.length) {
      if (pipeline.pushed) {
        const finished = await api<ParentBuildRun>(`/kc/courses/${courseId}/parent-build/finish`, { method: "POST" });
        if (finished.status === "running") {
          await api(`/kc/courses/${courseId}/parent-build/park`, { method: "POST" });
        }
      } else {
        await api(`/kc/courses/${courseId}/parent-build/park`, { method: "POST" });
      }
      return;
    }
    const ready = view.pending.filter((lesson) => !held.has(lesson.id));
    if (!ready.length) {
      if (!retriedHeld) {
        retriedHeld = true;
        held.clear();
        continue;
      }
      await stop(courseId, parentModelFailure(providerErrorKind(lastFailure), lastFailure));
      return;
    }
    const batch = ready.slice(0, 2);
    await mark(courseId, "lessons", null, batch.map((lesson) => lesson.id));
    const result = await writeLessons(batch, (lesson) => writeOne(courseId, chosen, lesson.id), 2);
    if (result.failed.length) {
      lastFailure = result.failed[0]?.error;
      for (const item of result.failed) held.add(item.job.id);
    }
  }
}

async function writeOne(courseId: string, model: KcModel, nodeId: string): Promise<void> {
  const course = await api<{ lesson_format?: string }>(`/kc/courses/${courseId}`);
  const message =
    course.lesson_format === "blocks"
      ? "Write the activities for this lesson."
      : "Write the outcomes and key items for this lesson.";
  const bundle = await api<StageBundle>(`/kc/nodes/${nodeId}/creator-prompt`, {
    method: "POST",
    body: JSON.stringify({ message, model }),
  });
  await runModelAttempt(
    {
      replyAttempts: 4,
      generate: (note) =>
        generateStageObject(model, {
          instructions: bundle.system_prompt,
          prompt: note ? `${bundle.user_prompt}\n\n${note}` : bundle.user_prompt,
          schema: bundle.schema,
          maxOutputTokens: LESSON_TOKEN_LIMIT,
          onPartial: () => undefined,
        }),
      accept: async (result) => {
        try {
          const stored = await api<{ written?: boolean; placeholder?: boolean; stock_passage?: boolean }>(
            `/kc/courses/${courseId}/parent-build/lesson`,
            { method: "POST", body: JSON.stringify({ node_id: nodeId, result }) },
          );
          if (stored.placeholder) throw new Error("This lesson still has placeholder text.");
          if (stored.stock_passage) throw new Error("This lesson still has the stock passage.");
          if (!stored.written) throw new Error("This lesson could not be saved.");
        } catch (error) {
          if (error instanceof ApiError && error.status === 409) return;
          throw error;
        }
      },
    },
    () => {},
  );
}

function usableModel(model: string): KcModel | null {
  if (!isKcModel(model) || missingKeyMessage(model)) return null;
  return model;
}

function readRun(courseId: string): Promise<ParentBuildRun> {
  return api<ParentBuildRun>(`/kc/courses/${courseId}/parent-build`);
}

function readPipeline(courseId: string): Promise<KcPipeline> {
  return api<KcPipeline>(`/kc/courses/${courseId}/pipeline`);
}

function mark(courseId: string, step: string, unit: number | null, writing: string[]): Promise<ParentBuildRun> {
  return api<ParentBuildRun>(`/kc/courses/${courseId}/parent-build/progress`, {
    method: "POST",
    body: JSON.stringify({ step, unit, writing }),
  });
}

function stop(courseId: string, note: string, failedUnit?: number | null): Promise<ParentBuildRun> {
  return api<ParentBuildRun>(`/kc/courses/${courseId}/parent-build/stop`, {
    method: "POST",
    body: JSON.stringify({ note, failed_unit: failedUnit ?? null }),
  });
}
