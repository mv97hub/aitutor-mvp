import { MAP_OUTLINES, type MapOutlineId } from "./map-outlines.ts";
import { isCropOutlineId, type CourseOutline } from "./course-outlines.ts";

export type CourseMapPlace = { id: string; label: string; x: number; y: number };
export type CourseMapRoute = { id: string; label: string; place_ids: string[] };
export type CourseMap = {
  id: string;
  title: string;
  outline: MapOutlineId | string;
  places: CourseMapPlace[];
  routes: CourseMapRoute[];
  caption: string;
};

export function emptyCourseMap(id: string): CourseMap {
  return {
    id,
    title: "",
    outline: "europe-1914",
    places: [
      { id: "place-1", label: "Place 1", x: 30, y: 40 },
      { id: "place-2", label: "Place 2", x: 70, y: 55 },
    ],
    routes: [],
    caption: "",
  };
}

export function nextMapId(maps: { id: string }[]): string {
  let highest = 0;
  for (const item of maps) {
    const match = /^m(\d+)$/.exec(item.id);
    if (match) highest = Math.max(highest, Number(match[1]));
  }
  return `m${highest + 1}`;
}

export function asCourseMaps(raw: unknown): CourseMap[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter((item): item is CourseMap => Boolean(item) && typeof item === "object") as CourseMap[];
}

export function outlineChoices(crops: CourseOutline[] = []): { id: string; label: string }[] {
  return [
    ...MAP_OUTLINES.map((id) => ({ id, label: id })),
    ...crops.map((item) => ({ id: item.id, label: item.label })),
  ];
}

export function knownOutline(value: unknown, crops: CourseOutline[] = []): boolean {
  if (typeof value !== "string") return false;
  if ((MAP_OUTLINES as readonly string[]).includes(value)) return true;
  return isCropOutlineId(value) && crops.some((item) => item.id === value);
}
