/** App-owned schematic outlines. Authors place points; the model never supplies path data. */

export const MAP_OUTLINES = [
  "aegean",
  "europe-1914",
  "britain-india",
  "ww2-theaters",
  "pacific",
  "mediterranean",
  "western-europe",
] as const;

export type MapOutlineId = (typeof MAP_OUTLINES)[number];

export type MapOutline = {
  id: MapOutlineId;
  label: string;
  land: string[];
  water?: string[];
};

export const MAP_OUTLINE_SHAPES: Record<MapOutlineId, MapOutline> = {
  aegean: {
    id: "aegean",
    label: "Aegean and nearby seas",
    land: [
      "M18 28 C28 18, 48 16, 58 28 C62 40, 54 52, 42 58 C30 54, 18 44, 18 28 Z",
      "M62 22 C78 18, 92 28, 90 46 C86 58, 70 62, 60 52 C58 38, 58 28, 62 22 Z",
      "M22 68 C34 62, 48 66, 52 78 C46 90, 28 92, 18 82 C16 74, 18 70, 22 68 Z",
      "M70 70 C82 66, 92 74, 90 86 C82 94, 68 92, 64 82 C64 74, 66 72, 70 70 Z",
    ],
  },
  "europe-1914": {
    id: "europe-1914",
    label: "Pre-1914 Europe",
    land: [
      "M12 38 C22 18, 48 12, 70 22 C86 30, 92 48, 84 66 C74 84, 48 90, 28 80 C12 70, 6 52, 12 38 Z",
      "M18 22 C26 14, 38 16, 40 26 C34 32, 22 32, 18 22 Z",
    ],
  },
  "britain-india": {
    id: "britain-india",
    label: "Britain to India",
    land: [
      "M10 22 C18 14, 28 16, 30 28 C28 40, 18 46, 12 38 C8 32, 8 26, 10 22 Z",
      "M34 48 C48 42, 62 50, 58 64 C50 72, 36 68, 32 58 C30 52, 32 50, 34 48 Z",
      "M68 38 C82 28, 94 40, 90 58 C84 74, 70 78, 64 64 C60 52, 62 44, 68 38 Z",
    ],
  },
  "ww2-theaters": {
    id: "ww2-theaters",
    label: "Europe, North Africa, the Soviet Union, and the Pacific",
    land: [
      "M8 28 C18 16, 36 14, 46 26 C50 38, 42 50, 28 54 C14 50, 6 40, 8 28 Z",
      "M18 60 C32 56, 46 62, 44 76 C36 86, 18 86, 12 74 C10 66, 12 62, 18 60 Z",
      "M48 18 C68 10, 86 18, 88 36 C84 50, 66 54, 52 44 C46 34, 44 24, 48 18 Z",
      "M70 58 C84 52, 96 62, 92 78 C84 90, 68 90, 62 76 C60 66, 64 60, 70 58 Z",
    ],
  },
  pacific: {
    id: "pacific",
    label: "Pacific campaigns",
    land: [
      "M8 18 C18 12, 28 18, 26 30 C20 38, 8 36, 6 26 C6 22, 6 20, 8 18 Z",
      "M38 28 C46 24, 54 30, 50 40 C44 46, 36 42, 36 34 C36 30, 36 28, 38 28 Z",
      "M58 22 C68 16, 78 24, 74 36 C68 44, 56 40, 54 30 C54 26, 56 24, 58 22 Z",
      "M72 48 C84 42, 94 52, 90 66 C82 76, 68 74, 66 60 C66 54, 68 50, 72 48 Z",
      "M28 62 C40 56, 52 64, 48 78 C40 88, 24 86, 20 74 C18 68, 22 64, 28 62 Z",
    ],
  },
  mediterranean: {
    id: "mediterranean",
    label: "North Africa, Sicily, and Italy",
    land: [
      "M38 12 C52 8, 62 18, 58 34 C54 48, 42 52, 36 40 C32 28, 32 18, 38 12 Z",
      "M40 54 C48 50, 56 56, 52 64 C46 68, 38 64, 38 58 C38 56, 38 54, 40 54 Z",
      "M10 70 C30 62, 70 62, 90 72 C86 88, 50 94, 18 88 C8 84, 6 76, 10 70 Z",
    ],
  },
  "western-europe": {
    id: "western-europe",
    label: "Normandy and the western Allied advance",
    land: [
      "M8 28 C18 16, 32 18, 34 32 C30 44, 16 48, 10 38 C6 32, 6 30, 8 28 Z",
      "M28 40 C48 28, 78 32, 88 50 C90 68, 70 84, 46 82 C28 78, 18 60, 28 40 Z",
    ],
  },
};

export function isMapOutline(value: unknown): value is MapOutlineId {
  return typeof value === "string" && (MAP_OUTLINES as readonly string[]).includes(value);
}
