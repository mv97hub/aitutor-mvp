"use client";

import { useMemo } from "react";

/** Lightweight geometric confetti burst locked strictly to the Kinder Investor Deck palette.
 *  Automatically suppressed via CSS under `prefers-reduced-motion: reduce`.
 */
const DECK_COLORS = ["#2367D8", "#2F9D62", "#F4BF12", "#142034", "#EDF3FF"] as const;

export function ConfettiBurst({ active = true, count = 26 }: { active?: boolean; count?: number }) {
  const pieces = useMemo(() => {
    return Array.from({ length: count }, (_, idx) => {
      // Deterministic pseudo-random spread (SSR hydration-safe!)
      const angle = ((idx * 137.5) % 360) * (Math.PI / 180);
      const distance = 68 + ((idx * 29) % 115);
      const dx = Math.round(Math.cos(angle) * distance);
      const dy = Math.round(Math.sin(angle) * distance - 36);
      const rot = (idx * 53) % 360;
      const delay = (idx % 7) * 35;
      const color = DECK_COLORS[idx % DECK_COLORS.length];
      const shape = idx % 3 === 0 ? "circle" : idx % 3 === 1 ? "diamond" : "pill";
      return { idx, dx, dy, rot, delay, color, shape };
    });
  }, [count]);

  if (!active) return null;

  return (
    <div className="dfa-confetti-stage" aria-hidden="true">
      {pieces.map((p) => (
        <span
          key={p.idx}
          className={`dfa-confetti-piece is-${p.shape}`}
          style={
            {
              "--dx": `${p.dx}px`,
              "--dy": `${p.dy}px`,
              "--rot": `${p.rot}deg`,
              "--delay": `${p.delay}ms`,
              backgroundColor: p.color,
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  );
}
