/** Stream a goals-tutor reply before scoring finishes, without leaking a check answer. */

export const SAFE_STREAM_REPLY = "Choose the option that fits best.";

export type TutorStreamEvent =
  | { event: "reply"; text: string }
  | { event: "session"; session: unknown }
  | { event: "error"; message: string };

export function wantsTutorStream(req: Request, body?: { stream?: unknown }): boolean {
  if (body?.stream === true) return true;
  const accept = req.headers.get("accept") || "";
  return accept.includes("text/event-stream");
}

function fold(text: string): string {
  return text.toLowerCase().replace(/\s+/g, " ").trim();
}

function checkAnswer(check: unknown): string {
  if (!check || typeof check !== "object" || Array.isArray(check)) return "";
  const row = check as { present?: unknown; answer_text?: unknown; options?: unknown; correct_index?: unknown };
  if (row.present !== true) return "";
  const options = Array.isArray(row.options) ? row.options.map((item) => String(item || "")) : [];
  const index = typeof row.correct_index === "number" ? row.correct_index : Number(row.correct_index);
  const fromIndex = Number.isInteger(index) && index >= 0 && index < options.length ? options[index] : "";
  return String(row.answer_text || fromIndex || "").trim();
}

const ASKS_TO_CHOOSE =
  /\b(?:choose|pick|select)\b.{0,48}\b(?:option|answer|choice)s?\b|\bwhich (?:option|answer|choice)\b|\bchoose one\b/i;
const PROMISES_CARD =
  /\btry the card\b|\bon the card\b|\bfrom the card\b|\bquick[- ]check card\b|\bchoose from the card\b|\bpick from the card\b/i;

/** Hold a streamed line that talks about a card until the API says whether the check opens. */
export function replyNeedsCheckPreview(reply: string): boolean {
  const text = String(reply || "");
  return ASKS_TO_CHOOSE.test(text) || PROMISES_CARD.test(text);
}

/** Hide a streamed reply that already states the quick-check answer. */
export function publicTutorReply(reply: string, check: unknown): string {
  const text = reply.trim();
  if (!text) return "";
  const answer = checkAnswer(check);
  if (answer && fold(text).includes(fold(answer))) return SAFE_STREAM_REPLY;
  return text;
}

export function replyReadyToShow(partial: unknown): { ready: boolean; text: string } {
  if (!partial || typeof partial !== "object" || Array.isArray(partial)) return { ready: false, text: "" };
  const row = partial as Record<string, unknown>;
  const reply = typeof row.reply === "string" ? row.reply : "";
  if (!reply.trim()) return { ready: false, text: "" };
  const later =
    row.safety_flag !== undefined ||
    row.quick_check !== undefined ||
    row.diagram !== undefined ||
    row.suggestions !== undefined ||
    row.seen !== undefined;
  if (!later) return { ready: false, text: "" };
  // Usual turns may omit quick_check. Wait until a field after reply exists,
  // and if a check object has started, wait until that object is present.
  if (
    row.quick_check === undefined &&
    row.diagram === undefined &&
    row.suggestions === undefined &&
    row.seen === undefined
  ) {
    return { ready: false, text: "" };
  }
  return { ready: true, text: publicTutorReply(reply, row.quick_check) };
}

export function encodeTutorEvent(event: TutorStreamEvent): string {
  if (event.event === "reply") return `event: reply\ndata: ${JSON.stringify({ text: event.text })}\n\n`;
  if (event.event === "session") return `event: session\ndata: ${JSON.stringify(event.session)}\n\n`;
  return `event: error\ndata: ${JSON.stringify({ message: event.message })}\n\n`;
}

export function tutorStreamResponse(run: (send: (event: TutorStreamEvent) => void) => Promise<void>): Response {
  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      const send = (event: TutorStreamEvent) => {
        controller.enqueue(encoder.encode(encodeTutorEvent(event)));
      };
      controller.enqueue(encoder.encode(`: ${" ".repeat(2048)}\n\n`));
      controller.enqueue(encoder.encode(`: ${" ".repeat(16384)}\n\n`));
      try {
        await run(send);
      } catch (error) {
        const message = error instanceof Error ? error.message : "The tutor could not answer.";
        send({ event: "error", message });
      } finally {
        controller.close();
      }
    },
  });
  return new Response(stream, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
    },
  });
}

export async function readTutorStream(
  response: Response,
  onReply: (text: string) => void,
): Promise<unknown> {
  const reader = response.body?.getReader();
  if (!reader) throw new Error("The tutor could not answer.");
  const decoder = new TextDecoder();
  let buffer = "";
  let session: unknown = null;
  let error = "";
  const take = (block: string) => {
    const lines = block.split("\n");
    let event = "message";
    const data: string[] = [];
    for (const line of lines) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).trim());
    }
    if (!data.length) return;
    const payload = JSON.parse(data.join("\n")) as { text?: string; message?: string };
    if (event === "reply" && typeof payload.text === "string") onReply(payload.text);
    else if (event === "session") session = payload;
    else if (event === "error") error = payload.message || "The tutor could not answer.";
  };
  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";
    for (const part of parts) take(part);
    if (done) break;
  }
  if (buffer.trim()) take(buffer);
  if (error) throw new Error(error);
  if (session == null) throw new Error("The tutor could not answer.");
  return session;
}
