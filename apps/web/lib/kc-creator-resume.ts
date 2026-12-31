/** Last mobile creator place, so closing the page and opening it again resumes the draft. */

import { creatorPageHref, studioHref } from "./kc-creator-surface.ts";

export const MOBILE_STUDIO_RESUME_KEY = "kc-mobile-studio-resume";
export const MOBILE_CREATOR_RESUME_KEY = "kc-mobile-creator-resume";
export const MOBILE_RESUME_MAX_AGE = 60 * 60 * 24 * 365;

export type MobileStudioPane = "courses" | "outline" | "work" | "ai";

export type MobileStudioResume = {
  course: string;
  kc?: string;
  mode?: "chat";
  model?: string;
  pane?: MobileStudioPane;
};

export type MobileCreatorResume = {
  course: string;
  kc?: string;
  model?: string;
};

const ID = /^[0-9a-zA-Z_-]{1,80}$/;

function cleanId(value: unknown): string | undefined {
  if (typeof value !== "string") return undefined;
  const trimmed = value.trim();
  return ID.test(trimmed) ? trimmed : undefined;
}

function cleanModel(value: unknown): string | undefined {
  if (typeof value !== "string") return undefined;
  const trimmed = value.trim();
  return trimmed && trimmed.length <= 80 ? trimmed : undefined;
}

function cleanPane(value: unknown): MobileStudioPane | undefined {
  if (value === "courses" || value === "outline" || value === "work" || value === "ai") return value;
  return undefined;
}

function decodeCookie(raw: string): string {
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export function parseStudioResume(raw: string | null | undefined): MobileStudioResume | null {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(decodeCookie(raw)) as Record<string, unknown>;
    const course = cleanId(parsed.course);
    if (!course) return null;
    const resume: MobileStudioResume = { course };
    const kc = cleanId(parsed.kc);
    const model = cleanModel(parsed.model);
    const pane = cleanPane(parsed.pane);
    if (kc) resume.kc = kc;
    if (parsed.mode === "chat") resume.mode = "chat";
    if (model) resume.model = model;
    if (pane) resume.pane = pane;
    return resume;
  } catch {
    return null;
  }
}

export function parseCreatorResume(raw: string | null | undefined): MobileCreatorResume | null {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(decodeCookie(raw)) as Record<string, unknown>;
    const course = cleanId(parsed.course);
    if (!course) return null;
    const resume: MobileCreatorResume = { course };
    const kc = cleanId(parsed.kc);
    const model = cleanModel(parsed.model);
    if (kc) resume.kc = kc;
    if (model) resume.model = model;
    return resume;
  } catch {
    return null;
  }
}

export function studioResumeFromQuery(query: {
  course?: string;
  kc?: string;
  mode?: string;
  model?: string;
  pane?: string;
}): MobileStudioResume | null {
  const course = cleanId(query.course);
  if (!course) return null;
  const resume: MobileStudioResume = { course };
  const kc = cleanId(query.kc);
  const model = cleanModel(query.model);
  const pane = cleanPane(query.pane);
  if (kc) resume.kc = kc;
  if (query.mode === "chat") resume.mode = "chat";
  if (model) resume.model = model;
  if (pane) resume.pane = pane;
  return resume;
}

export function creatorResumeFromQuery(query: {
  course?: string;
  kc?: string;
  model?: string;
}): MobileCreatorResume | null {
  const course = cleanId(query.course);
  if (!course) return null;
  const resume: MobileCreatorResume = { course };
  const kc = cleanId(query.kc);
  const model = cleanModel(query.model);
  if (kc) resume.kc = kc;
  if (model) resume.model = model;
  return resume;
}

export function resumeStudioHref(
  resume: MobileStudioResume | null,
  courseIds: readonly string[],
): string | null {
  if (!resume || !courseIds.includes(resume.course)) return null;
  return studioHref("mobile", {
    course: resume.course,
    kc: resume.kc,
    mode: resume.mode,
    model: resume.model,
    pane: resume.pane,
  });
}

export function resumeCreatorHref(
  resume: MobileCreatorResume | null,
  courseIds: readonly string[],
): string | null {
  if (!resume || !courseIds.includes(resume.course)) return null;
  return creatorPageHref("mobile", {
    course: resume.course,
    kc: resume.kc,
    model: resume.model,
  });
}

export function serializeResume(resume: MobileStudioResume | MobileCreatorResume): string {
  return JSON.stringify(resume);
}

export function resumeCookie(name: string, value: string): string {
  return `${name}=${encodeURIComponent(value)}; Path=/; Max-Age=${MOBILE_RESUME_MAX_AGE}; SameSite=Lax`;
}
