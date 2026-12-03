import { ApiError, api } from "@/lib/api";
import type { ParentBuilderCourse } from "@/lib/parent-builder";
import { knownId } from "@/lib/parent";
import { parentModelFailure, providerErrorKind, runModelAttempt } from "@/lib/kc-stage";
import { checkedStageModel, generateStageObject } from "@/lib/kc-stage-model";

export const runtime = "nodejs";
export const maxDuration = 120;

/** The read is a short card: a name, one sentence, and any examples. */
const READ_TOKENS = 800;

type PromptBundle = {
  system_prompt: string;
  user_prompt: string;
  output_schema: Record<string, unknown>;
};

function statusOf(error: unknown): number {
  return error instanceof ApiError ? error.status : 400;
}

function sentence(error: unknown): string {
  return parentModelFailure(providerErrorKind(error), error);
}

function jsonFailure(message: string, status: number, course?: ParentBuilderCourse | null) {
  return Response.json({ error: message, course: course ?? null }, { status });
}

async function remember(
  parentId: string,
  courseId: string,
  error: string,
  understood: boolean,
): Promise<ParentBuilderCourse | null> {
  try {
    return await api<ParentBuilderCourse>(`/parents/${parentId}/courses/${courseId}/describe/failure`, {
      method: "POST",
      body: JSON.stringify({ error, understood }),
    });
  } catch {
    return null;
  }
}

export async function POST(request: Request) {
  let body: { parentId?: string; courseId?: string; message?: string; model?: string; audience?: string };
  try {
    body = (await request.json()) as typeof body;
  } catch {
    return jsonFailure("The request could not be read.", 400);
  }
  const parentId = knownId(body.parentId);
  const courseId = knownId(body.courseId);
  if (!parentId || !courseId) return jsonFailure("Choose a course first.", 400);

  let model;
  try {
    model = checkedStageModel(String(body.model || ""));
  } catch (error) {
    const message = sentence(error);
    const course = await remember(parentId, courseId, message, false);
    return jsonFailure(message, 400, course);
  }

  let prompt: PromptBundle;
  try {
    prompt = await api<PromptBundle>(`/parents/${parentId}/courses/${courseId}/describe/prompt`, {
      method: "POST",
      body: JSON.stringify({ message: String(body.message || ""), model }),
    });
  } catch (error) {
    return jsonFailure(sentence(error), statusOf(error));
  }

  const audience = String(body.audience || "");
  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    async start(controller) {
      const send = (event: unknown) => {
        try {
          controller.enqueue(encoder.encode(`${JSON.stringify(event)}\n`));
        } catch {
          /* The reader has gone. */
        }
      };
      try {
        const course = await runModelAttempt(
          {
            generate: (note) =>
              generateStageObject(
                model,
                {
                  instructions: note ? `${prompt.system_prompt}\n${note}` : prompt.system_prompt,
                  prompt: prompt.user_prompt,
                  schema: prompt.output_schema,
                  maxOutputTokens: READ_TOKENS,
                  onPartial: () => {},
                },
                request.signal,
              ),
            accept: (result) =>
              api<ParentBuilderCourse>(`/parents/${parentId}/courses/${courseId}/describe`, {
                method: "POST",
                body: JSON.stringify({ result, audience }),
              }),
          },
          (event) => send(event),
        );
        send({ type: "done", course });
      } catch (error) {
        const message = sentence(error);
        const course = await remember(parentId, courseId, message, false);
        send({ type: "error", message, course });
      } finally {
        try {
          controller.close();
        } catch {
          /* Already closed. */
        }
      }
    },
  });
  return new Response(stream, {
    headers: {
      "Content-Type": "application/x-ndjson; charset=utf-8",
      "Cache-Control": "no-store, no-transform",
    },
  });
}
