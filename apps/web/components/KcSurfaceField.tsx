import type { CreatorSurface } from "@/lib/kc-creator-surface";

/** Hidden on the desktop creator. The phone creator posts this so saves stay on the phone routes. */
export function KcSurfaceField({ surface }: { surface?: CreatorSurface }) {
  if (surface !== "mobile") return null;
  return <input type="hidden" name="surface" value="mobile" />;
}
