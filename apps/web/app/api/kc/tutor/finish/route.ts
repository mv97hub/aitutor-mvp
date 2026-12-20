import { api, ApiError } from "@/lib/api";

export const runtime = "nodejs";

export async function POST(req: Request) {
  let body: { sessionId?: string; revision?: number };
  try {
    body = (await req.json()) as { sessionId?: string; revision?: number };
  } catch {
    return new Response("Expected JSON with sessionId and revision.", { status: 400 });
  }
  if (!body.sessionId) return new Response("sessionId is required.", { status: 400 });
  try {
    const session = await api(`/kc/tutor/sessions/${encodeURIComponent(body.sessionId)}/items/finish`, {
      method: "POST",
      body: JSON.stringify({ revision: typeof body.revision === "number" ? body.revision : 0 }),
    });
    return Response.json(session);
  } catch (error) {
    const message = error instanceof Error ? error.message : "The topic could not be finished.";
    const status = error instanceof ApiError ? error.status : 502;
    return new Response(message, { status });
  }
}
