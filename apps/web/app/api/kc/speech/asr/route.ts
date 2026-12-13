import { handleAsrPost } from "@/lib/speech-asr-handler";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function POST(req: Request) {
  return handleAsrPost(req);
}
