/** Tutor and child model calls must finish. A hung call freezes the harness loop. */
export const MODEL_CALL_TIMEOUT_MS = 60_000;

export function modelCallSignal(): AbortSignal {
  return AbortSignal.timeout(MODEL_CALL_TIMEOUT_MS);
}
