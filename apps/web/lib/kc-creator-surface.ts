/** Desktop and phone course-creator routes share the same actions. */

export type CreatorSurface = "desktop" | "mobile";

export const KC_STUDIO = "/kc-studio";
export const KC_STUDIO_MOBILE = "/kc-studio-mobile";
export const KC_CREATOR = "/kc-creator";
export const KC_CREATOR_MOBILE = "/kc-creator-mobile";

export function creatorSurfaceOf(value: string | null | undefined): CreatorSurface {
  return value === "mobile" ? "mobile" : "desktop";
}

export function studioRoot(surface: CreatorSurface = "desktop"): string {
  return surface === "mobile" ? KC_STUDIO_MOBILE : KC_STUDIO;
}

export function creatorRoot(surface: CreatorSurface = "desktop"): string {
  return surface === "mobile" ? KC_CREATOR_MOBILE : KC_CREATOR;
}

export function withQuery(path: string, query: Record<string, string | undefined | null>): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value) params.set(key, value);
  }
  const encoded = params.toString();
  return encoded ? `${path}?${encoded}` : path;
}

export function studioHref(
  surface: CreatorSurface,
  query: Record<string, string | undefined | null> = {},
): string {
  return withQuery(studioRoot(surface), query);
}

export function creatorPageHref(
  surface: CreatorSurface,
  query: Record<string, string | undefined | null> = {},
): string {
  return withQuery(creatorRoot(surface), query);
}

export function surfaceFromForm(formData: FormData): CreatorSurface {
  return creatorSurfaceOf(String(formData.get("surface") || ""));
}
