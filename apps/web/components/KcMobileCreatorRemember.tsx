"use client";

import { useEffect } from "react";

import {
  MOBILE_CREATOR_RESUME_KEY,
  MOBILE_STUDIO_RESUME_KEY,
  creatorResumeFromQuery,
  resumeCookie,
  serializeResume,
  studioResumeFromQuery,
} from "@/lib/kc-creator-resume";

/** Remember the open mobile course so a later visit with no query can resume it. */
export function KcMobileCreatorRemember({
  kind,
  course,
  kc,
  mode,
  model,
  pane,
}: {
  kind: "studio" | "creator";
  course: string;
  kc?: string | null;
  mode?: "wizard" | "chat";
  model?: string | null;
  pane?: string | null;
}) {
  useEffect(() => {
    const resume =
      kind === "studio"
        ? studioResumeFromQuery({
            course,
            kc: kc ?? undefined,
            mode: mode === "chat" ? "chat" : undefined,
            model: model ?? undefined,
            pane: pane ?? undefined,
          })
        : creatorResumeFromQuery({
            course,
            kc: kc ?? undefined,
            model: model ?? undefined,
          });
    if (!resume) return;
    const key = kind === "studio" ? MOBILE_STUDIO_RESUME_KEY : MOBILE_CREATOR_RESUME_KEY;
    const value = serializeResume(resume);
    try {
      window.localStorage.setItem(key, value);
    } catch {
      /* Private mode can block storage. The cookie still resumes the next visit. */
    }
    document.cookie = resumeCookie(key, value);
  }, [kind, course, kc, mode, model, pane]);

  return null;
}
