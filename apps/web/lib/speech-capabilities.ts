/** Standalone Web & Mobile speech capability guards (Decision D1).
 * Both TTS and microphone are disabled inside Kinder Desktop Electron <webview> guests.
 */

export function isEmbeddedKinderDesktop(userAgent?: string | null): boolean {
  const ua =
    typeof userAgent === "string"
      ? userAgent
      : typeof navigator !== "undefined"
        ? navigator.userAgent
        : "";
  return /\bElectron\//i.test(ua) || /\bKinderComputers\//i.test(ua);
}

export function isEmbeddedDesktopRequest(req: Request): boolean {
  const ua = req.headers.get("user-agent") || "";
  const embeddedHeader = (req.headers.get("x-kinder-embedded") || "").trim().toLowerCase();
  if (embeddedHeader === "1" || embeddedHeader === "true" || embeddedHeader === "yes") {
    return true;
  }
  return isEmbeddedKinderDesktop(ua);
}

export function embeddedDesktopForbiddenResponse(): Response {
  return Response.json(
    {
      detail: "Speech endpoints are disabled inside embedded desktop guests.",
      code: "SPEECH_DISABLED_IN_EMBEDDED_DESKTOP",
    },
    { status: 403 },
  );
}

export function browserCanRecordAudio(): boolean {
  if (typeof window === "undefined" || typeof navigator === "undefined") return false;
  if (isEmbeddedKinderDesktop(navigator.userAgent)) return false;
  return Boolean(navigator.mediaDevices && typeof navigator.mediaDevices.getUserMedia === "function");
}

export function browserCanPlayAudio(): boolean {
  if (typeof window === "undefined" || typeof navigator === "undefined") return false;
  if (isEmbeddedKinderDesktop(navigator.userAgent)) return false;
  return typeof Audio !== "undefined";
}
