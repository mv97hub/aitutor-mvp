/**
 * What the Describe step shows, and the two calls it makes.
 * The model call stays in the route. These helpers do not import the AI SDK.
 */

import { api } from "./api.ts";
import { pipelineAction, readEvents, stageRunner } from "./kc-pipeline.ts";
import { parentModelFailure, providerErrorKind, type ProviderErrorKind, type StageEvent } from "./kc-stage.ts";
import type { ParentBuilderCourse } from "./parent-builder.ts";

export {
  audienceFromChild,
  briefIsStale,
  describeGreeting,
  describeResume,
  type DescribeSnapshot,
  type DescribeView,
} from "./parent-describe-view.ts";

export type ReadEvent =
  | { type: "retry"; message: string; kind: ProviderErrorKind; wait: number }
  | { type: "done"; course: ParentBuilderCourse }
  | { type: "error"; message: string; course?: ParentBuilderCourse | null };

const READ_ROUTE = "/api/kc/parent-describe";

export async function readParentMessage(
  input: { parentId: string; courseId: string; message: string; model: string; audience: string },
  onRetry: (event: { kind: ProviderErrorKind; wait: number }) => void,
): Promise<ParentBuilderCourse> {
  const response = await fetch(READ_ROUTE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("ndjson")) {
    const body = (await response.json()) as { error?: string; course?: ParentBuilderCourse };
    if (!response.ok) {
      const error = new Error(body.error || "That did not work. You can fill in the form instead.");
      if (body.course) (error as Error & { course?: ParentBuilderCourse }).course = body.course;
      throw error;
    }
    if (!body.course) throw new Error("The course could not be read.");
    return body.course;
  }
  if (!response.ok || !response.body) {
    throw new Error("That did not work. You can fill in the form instead.");
  }
  let course: ParentBuilderCourse | null = null;
  let failure = "";
  for await (const event of readEvents(response.body)) {
    const read = event as StageEvent | ReadEvent;
    if (read.type === "retry") onRetry({ kind: read.kind, wait: read.wait });
    if (read.type === "done" && "course" in read) course = read.course;
    if (read.type === "error") {
      failure = read.message;
      if ("course" in read && read.course) course = read.course;
    }
  }
  if (failure) {
    const error = new Error(failure);
    if (course) (error as Error & { course?: ParentBuilderCourse }).course = course;
    throw error;
  }
  if (!course) throw new Error("The stream ended before the course was saved.");
  return course;
}

/** The brief only. The outline is a later step and is not started here. */
export async function writeParentBrief(
  courseId: string,
  model: string,
  onRetry: (event: { kind: ProviderErrorKind; wait: number }) => void,
): Promise<void> {
  const run = stageRunner(courseId, model, () => 0);
  await run({ stage: "brief", unit: null }, (event) => {
    if (event.type === "retry") onRetry({ kind: event.kind, wait: event.wait });
  });
}

export async function answerParentQuestions(
  courseId: string,
  answers: { question: string; answer: string }[],
  skip: boolean,
): Promise<void> {
  await pipelineAction(courseId, "answers", { answers, skip });
}

export async function confirmParentStandards(
  courseId: string,
  statements: { code: string; text: string }[],
): Promise<void> {
  await pipelineAction(courseId, "standards", { statements, confirm: true });
}

export function reloadParentCourse(parentId: string, courseId: string): Promise<ParentBuilderCourse> {
  return api<ParentBuilderCourse>(`/parents/${parentId}/courses/${courseId}`);
}

const modelHolds = new Set<string>();

/** While a read or a brief is running, an autosave must not write over that result. */
export function holdModelSave(courseId: string): void {
  modelHolds.add(courseId);
}

export function releaseModelSave(courseId: string): void {
  modelHolds.delete(courseId);
}

export function modelSaveHeld(courseId: string): boolean {
  return modelHolds.has(courseId);
}

export async function saveDescribeFailure(
  parentId: string,
  courseId: string,
  error: unknown,
  understood: boolean,
): Promise<ParentBuilderCourse> {
  const kind = providerErrorKind(error);
  const message = parentModelFailure(kind, error);
  return api<ParentBuilderCourse>(`/parents/${parentId}/courses/${courseId}/describe/failure`, {
    method: "POST",
    body: JSON.stringify({ error: message, understood }),
  });
}
