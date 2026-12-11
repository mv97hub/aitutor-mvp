"use client";

import { useEffect, useState } from "react";

import { SoundIcon } from "@/components/learn/art/KinderIcons";
import { isSoundMuted, toggleSoundMuted } from "@/lib/learn-sound";

export function SoundToggleButton({ compact = false }: { compact?: boolean }) {
  // Deterministic SSR initial state (false -> sound on) synced on mount.
  const [muted, setMuted] = useState(false);

  useEffect(() => {
    setMuted(isSoundMuted());
    function handleChange() {
      setMuted(isSoundMuted());
    }
    window.addEventListener("kinder-sound-change", handleChange);
    return () => window.removeEventListener("kinder-sound-change", handleChange);
  }, []);

  return (
    <button
      type="button"
      className={`dfa-sound-btn${muted ? " is-muted" : ""}${compact ? " is-compact" : ""}`}
      aria-pressed={!muted}
      aria-label={muted ? "Unmute sound effects" : "Mute sound effects"}
      title={muted ? "Sound effects off — click to turn on" : "Sound effects on — click to mute"}
      onClick={() => setMuted(toggleSoundMuted())}
    >
      <SoundIcon muted={muted} size={17} />
      {!compact ? <span>{muted ? "Muted" : "Sound"}</span> : null}
    </button>
  );
}
