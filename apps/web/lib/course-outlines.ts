export type CourseOutline = {
  id: string;
  label: string;
  region: string;
  source: "natural-earth";
  land: string[];
  borders: string[];
  bbox?: number[];
};

export type PendingMapOutline =
  | {
      status: "pending";
      outline: CourseOutline;
      label: string;
      region: string;
    }
  | {
      status: "ambiguous";
      label: string;
      candidates: { id: string; label: string; region: string }[];
      message: string;
    };

const CROP_ID = /^crop-[a-z0-9-]{1,26}$/;
const PATH = /^[MLZ0-9.\- ]+$/;

export function isCropOutlineId(value: unknown): value is string {
  return typeof value === "string" && CROP_ID.test(value);
}

function pathOk(value: unknown): value is string {
  return typeof value === "string" && value.includes("M") && value.length <= 20000 && PATH.test(value);
}

export function asCourseOutline(raw: unknown): CourseOutline | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const item = raw as Record<string, unknown>;
  if (!isCropOutlineId(item.id) || item.source !== "natural-earth") return null;
  if (typeof item.label !== "string" || !item.label.trim()) return null;
  if (!Array.isArray(item.land) || item.land.length === 0 || !item.land.every(pathOk)) return null;
  if (!Array.isArray(item.borders) || !item.borders.every(pathOk)) return null;
  return {
    id: item.id,
    label: item.label.trim(),
    region: typeof item.region === "string" && item.region.trim() ? item.region.trim() : item.label.trim(),
    source: "natural-earth",
    land: item.land,
    borders: item.borders,
    bbox: Array.isArray(item.bbox) ? item.bbox.filter((entry): entry is number => typeof entry === "number") : undefined,
  };
}

export function asCourseOutlines(raw: unknown): CourseOutline[] {
  if (!Array.isArray(raw)) return [];
  const kept: CourseOutline[] = [];
  const seen = new Set<string>();
  for (const item of raw) {
    const checked = asCourseOutline(item);
    if (!checked || seen.has(checked.id)) continue;
    seen.add(checked.id);
    kept.push(checked);
  }
  return kept;
}

export function asPendingMapOutline(raw: unknown): PendingMapOutline | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const item = raw as Record<string, unknown>;
  if (item.status === "ambiguous") {
    const candidates = Array.isArray(item.candidates)
      ? item.candidates
          .map((entry) => {
            if (!entry || typeof entry !== "object") return null;
            const row = entry as Record<string, unknown>;
            const label = typeof row.label === "string" ? row.label.trim() : "";
            if (!label) return null;
            return {
              id: typeof row.id === "string" ? row.id : label,
              label,
              region: typeof row.region === "string" ? row.region : label,
            };
          })
          .filter((entry): entry is { id: string; label: string; region: string } => Boolean(entry))
      : [];
    if (!candidates.length) return null;
    return {
      status: "ambiguous",
      label: typeof item.label === "string" ? item.label : "Region",
      candidates,
      message: typeof item.message === "string" ? item.message : "That name matches more than one region. Pick one.",
    };
  }
  const outline = asCourseOutline(item.outline ?? item);
  if (!outline) return null;
  return {
    status: "pending",
    outline,
    label: typeof item.label === "string" ? item.label : outline.label,
    region: typeof item.region === "string" ? item.region : outline.region,
  };
}

export function outlineShape(
  outline: string,
  crops: CourseOutline[],
): { land: string[]; borders: string[]; regions: { id: string; paths: string[] }[] } | null {
  const crop = crops.find((item) => item.id === outline);
  if (!crop) return null;
  return { land: crop.land, borders: crop.borders, regions: [] };
}
