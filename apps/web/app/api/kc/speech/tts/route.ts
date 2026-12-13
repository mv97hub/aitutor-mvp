import { handleTtsPost } from "@/lib/speech-tts-handler";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function POST(req: Request) {
  return handleTtsPost(req);
}
