"use client";

import { useState } from "react";

import { TutorAvatar } from "@/components/TutorAvatar";
import { playCompanionChirp } from "@/lib/learn-sound";

export type MascotMood = "idle" | "curious" | "thinking" | "celebrating" | "encouraging";
export type CompanionId = "kinder" | "pip" | "atlas" | "nova" | "bram";

const COMPANION_ORDER: CompanionId[] = ["kinder", "pip", "atlas", "nova", "bram"];

const COMPANION_META: Record<
  CompanionId,
  { name: string; role: string; lines: string[] }
> = {
  kinder: {
    name: "Kinder",
    role: "Your learning buddy",
    lines: [
      "Every big idea starts with one question!",
      "Take your time — thinking beats rushing.",
      "Let's see what you discover next!",
    ],
  },
  pip: {
    name: "Pip",
    role: "Guidebook Owl",
    lines: [
      "Hoo-ray! Peek at the Guidebook anytime.",
      "Spotting patterns makes tricky ideas click!",
      "Look closely at the clues — you've got this.",
    ],
  },
  atlas: {
    name: "Atlas",
    role: "Trail Fox",
    lines: [
      "Ready to explore the next bend on the trail?",
      "One bold step at a time!",
      "Try a Jump Check if you already know this!",
    ],
  },
  nova: {
    name: "Nova",
    role: "Lab Otter",
    lines: [
      "Test your prediction like a scientist!",
      "Mistakes are just awesome data points.",
      "Explaining it in your own words locks it in!",
    ],
  },
  bram: {
    name: "Bram",
    role: "Scholar Bear",
    lines: [
      "Steady steps build lasting mastery.",
      "You're building real brain strength!",
      "Proud of how hard you're thinking today!",
    ],
  },
};

export function companionForUnit(unitIndex: number): CompanionId {
  return COMPANION_ORDER[Math.abs(unitIndex) % COMPANION_ORDER.length];
}

/** Living animated "Kinder" desktop monitor hero mascot (echoing Kinder's canonical open-ring + gold-screen mark). */
export function KinderMascot({
  mood = "idle",
  size = 84,
  prop = "none",
  interactive = false,
  className = "",
}: {
  mood?: MascotMood;
  size?: number;
  prop?: "none" | "star" | "book" | "crown";
  interactive?: boolean;
  className?: string;
}) {
  const [hopping, setHopping] = useState(false);

  function triggerHop() {
    if (!interactive) return;
    playCompanionChirp();
    setHopping(true);
    window.setTimeout(() => setHopping(false), 520);
  }

  const celebrating = mood === "celebrating";
  const thinking = mood === "thinking";
  const encouraging = mood === "encouraging";
  const curious = mood === "curious";

  return (
    <span
      className={`dfa-mascot dfa-mascot-kinder is-${mood}${hopping ? " is-hopping" : ""}${interactive ? " is-interactive" : ""} ${className}`.trim()}
      onClick={interactive ? triggerHop : undefined}
      role={interactive ? "button" : undefined}
      tabIndex={interactive ? 0 : undefined}
      aria-label={interactive ? "Kinder mascot — tap to say hi" : undefined}
      onKeyDown={
        interactive
          ? (e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                triggerHop();
              }
            }
          : undefined
      }
      style={{ width: size, height: size }}
    >
      <svg width={size} height={size} viewBox="0 0 112 112" fill="none" aria-hidden="true">
        {/* Soft shadow beneath stand */}
        <ellipse cx="56" cy="100" rx="22" ry="4.5" fill="#DCE5EE" className="dfa-mascot-shadow" />

        {/* Open signature halo ring (spinning subtle accent arc when thinking) */}
        <path
          d="M27.5 92.5C15.5 83.2 8 68.7 8 52.5C8 26 29.5 4.5 56 4.5C82.5 4.5 104 26 104 52.5C104 68.7 96.5 83.2 84.5 92.5"
          stroke={celebrating ? "#2F9D62" : "#142034"}
          strokeWidth="3.5"
          strokeLinecap="round"
        />
        {thinking ? (
          <path
            d="M56 4.5C74 4.5 89.5 14.5 97.5 29"
            stroke="#2367D8"
            strokeWidth="4.5"
            strokeLinecap="round"
            className="dfa-mascot-think-arc"
          />
        ) : null}

        {/* Celebration sparkles */}
        {celebrating ? (
          <g className="dfa-mascot-sparkles">
            <path d="M18 22L20 26L24 28L20 30L18 34L16 30L12 28L16 26L18 22Z" fill="#F4BF12" />
            <path d="M94 20L95.6 23.2L99 24.8L95.6 26.4L94 29.6L92.4 26.4L89 24.8L92.4 23.2L94 20Z" fill="#2367D8" />
            <circle cx="96" cy="40" r="3" fill="#2F9D62" />
          </g>
        ) : null}

        {/* Cute floating hands */}
        <g className="dfa-mascot-hands">
          <circle
            cx={celebrating ? 18 : 20}
            cy={celebrating ? 42 : 60}
            r="6.5"
            fill="#2367D8"
            stroke="#142034"
            strokeWidth="2.4"
          />
          <circle
            cx={celebrating ? 94 : 92}
            cy={celebrating ? 42 : 60}
            r="6.5"
            fill="#2367D8"
            stroke="#142034"
            strokeWidth="2.4"
          />
        </g>

        {/* Optional tiny prop above monitor */}
        {prop === "crown" ? (
          <path
            d="M44 29L43 20L49.5 23.8L56 17L62.5 23.8L69 20L68 29H44Z"
            fill="#F4BF12"
            stroke="#142034"
            strokeWidth="2.2"
            strokeLinejoin="round"
          />
        ) : prop === "star" ? (
          <path
            d="M91 31L93.2 35.8L98.5 36.4L94.6 40L95.6 45.2L91 42.6L86.4 45.2L87.4 40L83.5 36.4L88.8 35.8L91 31Z"
            fill="#F4BF12"
            stroke="#142034"
            strokeWidth="1.8"
            strokeLinejoin="round"
          />
        ) : null}

        {/* Monitor outer shell + stand */}
        <g className="dfa-mascot-body">
          <rect
            x="27"
            y="30"
            width="58"
            height="44"
            rx="10"
            fill="#FFFFFF"
            stroke="#142034"
            strokeWidth="3.4"
          />
          {/* Warm Kinder Gold screen with subtle glossy highlight */}
          <rect
            x="33.5"
            y="36.5"
            width="45"
            height="31"
            rx="6"
            fill="#F4BF12"
            stroke="#142034"
            strokeWidth="2.2"
          />
          <path d="M38 40.5H50" stroke="#FEF9E7" strokeWidth="2.4" strokeLinecap="round" opacity="0.8" />

          {/* Expressive Eyes (blink animation) */}
          <g className="dfa-mascot-eyes">
            {celebrating ? (
              <>
                <path d="M44 50.5C45.3 47.6 48.7 47.6 50 50.5" stroke="#142034" strokeWidth="2.8" strokeLinecap="round" />
                <path d="M62 50.5C63.3 47.6 66.7 47.6 68 50.5" stroke="#142034" strokeWidth="2.8" strokeLinecap="round" />
              </>
            ) : (
              <>
                <circle cx={thinking ? 48.5 : 47} cy={thinking ? 48 : 50} r="3.4" fill="#142034" />
                <circle cx={thinking ? 66.5 : 65} cy={thinking ? 48 : 50} r="3.4" fill="#142034" />
                <circle cx={thinking ? 49.6 : 48.1} cy={thinking ? 46.9 : 48.9} r="1.2" fill="#FFFFFF" />
                <circle cx={thinking ? 67.6 : 66.1} cy={thinking ? 46.9 : 48.9} r="1.2" fill="#FFFFFF" />
              </>
            )}
          </g>

          {/* Subtle rosy/gold cheek ovals */}
          <ellipse cx="40.5" cy="56" rx="3" ry="1.8" fill="#8C6400" opacity="0.22" />
          <ellipse cx="71.5" cy="56" rx="3" ry="1.8" fill="#8C6400" opacity="0.22" />

          {/* Expressive Mouth */}
          {celebrating ? (
            <path d="M48 56C50.5 62.5 61.5 62.5 64 56Z" fill="#142034" />
          ) : thinking ? (
            <circle cx="58" cy="58.5" r="2.6" fill="#142034" />
          ) : encouraging ? (
            <path d="M50 58.5C53 60.5 59 60.5 62 58.5" stroke="#142034" strokeWidth="2.6" strokeLinecap="round" />
          ) : curious ? (
            <path d="M49.5 57.5C52.5 61.2 59.5 61.2 62.5 57" stroke="#142034" strokeWidth="2.6" strokeLinecap="round" />
          ) : (
            <path d="M49 56.5C52 61.5 60 61.5 63 56.5" stroke="#142034" strokeWidth="2.8" strokeLinecap="round" />
          )}

          {/* Stand neck & foot */}
          <path d="M56 74V85" stroke="#142034" strokeWidth="4" strokeLinecap="round" />
          <path d="M41 86.5H71" stroke="#142034" strokeWidth="4" strokeLinecap="round" />
        </g>
      </svg>
    </span>
  );
}

/** Pip the Owl — Guidebook & close-reading companion (Navy, Cobalt, Gold spectacles, Cool White). */
function PipOwlSvg({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 112 112" fill="none" aria-hidden="true">
      <ellipse cx="56" cy="100" rx="24" ry="4.5" fill="#DCE5EE" className="dfa-mascot-shadow" />
      <g className="dfa-mascot-body">
        {/* Ear tufts */}
        <path d="M32 34L26 19L43 26Z" fill="#142034" stroke="#142034" strokeWidth="2.2" strokeLinejoin="round" />
        <path d="M80 34L86 19L69 26Z" fill="#142034" stroke="#142034" strokeWidth="2.2" strokeLinejoin="round" />
        {/* Rounded Owl Body */}
        <rect x="26" y="24" width="60" height="68" rx="30" fill="#2367D8" stroke="#142034" strokeWidth="3.2" />
        {/* Wing flaps */}
        <path d="M26 52C16 56 15 72 26 77" fill="#142034" stroke="#142034" strokeWidth="2.6" strokeLinejoin="round" />
        <path d="M86 52C96 56 97 72 86 77" fill="#142034" stroke="#142034" strokeWidth="2.6" strokeLinejoin="round" />
        {/* Cool White belly & chest feathers */}
        <ellipse cx="56" cy="69" rx="20" ry="20" fill="#FBFDFF" />
        <path d="M47 64C49 66.5 52 66.5 54 64M58 64C60 66.5 63 66.5 65 64M52.5 72C54.5 74.5 57.5 74.5 59.5 72" stroke="#C6D4E3" strokeWidth="2.2" strokeLinecap="round" />
        {/* Oversized Gold Spectacles */}
        <circle cx="44.5" cy="46" r="10.5" fill="#FFFFFF" stroke="#F4BF12" strokeWidth="3.2" />
        <circle cx="67.5" cy="46" r="10.5" fill="#FFFFFF" stroke="#F4BF12" strokeWidth="3.2" />
        <path d="M55 46H57" stroke="#F4BF12" strokeWidth="3" strokeLinecap="round" />
        {/* Blinking Eyes */}
        <g className="dfa-mascot-eyes">
          <circle cx="45.5" cy="46" r="4" fill="#142034" />
          <circle cx="66.5" cy="46" r="4" fill="#142034" />
          <circle cx="47" cy="44.5" r="1.4" fill="#FFFFFF" />
          <circle cx="68" cy="44.5" r="1.4" fill="#FFFFFF" />
        </g>
        {/* Gold Beak */}
        <path d="M52 53L56 59.5L60 53H52Z" fill="#F4BF12" stroke="#142034" strokeWidth="1.8" strokeLinejoin="round" />
        {/* Tiny feet */}
        <path d="M44 92V96M48 92V96M64 92V96M68 92V96" stroke="#F4BF12" strokeWidth="3.2" strokeLinecap="round" />
      </g>
    </svg>
  );
}

/** Atlas the Fox — Winding-trail explorer companion (Gold coat, Navy tips, Cobalt scarf). */
function AtlasFoxSvg({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 112 112" fill="none" aria-hidden="true">
      <ellipse cx="56" cy="100" rx="25" ry="4.5" fill="#DCE5EE" className="dfa-mascot-shadow" />
      <g className="dfa-mascot-body">
        {/* Fluffy Tail */}
        <path d="M77 82C92 78 99 64 93 53C87 57 83 62 79 68" fill="#F4BF12" stroke="#142034" strokeWidth="3" strokeLinejoin="round" />
        <path d="M93 53C96 58 95 63 91 65L87 60L93 53Z" fill="#FBFDFF" />
        {/* Body */}
        <path d="M35 66C35 58 43 54 56 54C69 54 77 58 77 66V87C77 91 73 94 68 94H44C39 94 35 91 35 87V66Z" fill="#F4BF12" stroke="#142034" strokeWidth="3" />
        {/* White belly */}
        <ellipse cx="56" cy="79" rx="11" ry="12" fill="#FBFDFF" />
        {/* Cobalt Explorer Scarf */}
        <path d="M36 60C44 65 68 65 76 60L78 67C68 72 44 72 34 67L36 60Z" fill="#2367D8" stroke="#142034" strokeWidth="2.4" strokeLinejoin="round" />
        <path d="M64 68L70 81L60 80L57 69" fill="#2367D8" stroke="#142034" strokeWidth="2.2" strokeLinejoin="round" />
        {/* Pointed Fox Ears */}
        <path d="M31 38L26 16L47 28Z" fill="#F4BF12" stroke="#142034" strokeWidth="3" strokeLinejoin="round" />
        <path d="M81 38L86 16L65 28Z" fill="#F4BF12" stroke="#142034" strokeWidth="3" strokeLinejoin="round" />
        <path d="M31.5 29L29 20L39 25.5Z" fill="#142034" />
        <path d="M80.5 29L83 20L73 25.5Z" fill="#142034" />
        {/* Fox Head */}
        <path d="M29 44C29 31 41 25 56 25C71 25 83 31 83 44C83 55 71 62 56 62C41 62 29 55 29 44Z" fill="#F4BF12" stroke="#142034" strokeWidth="3" />
        {/* White cheeks */}
        <path d="M30 46C38 45 45 50 56 61C41 61 31 55 30 46Z" fill="#FBFDFF" />
        <path d="M82 46C74 45 67 50 56 61C71 61 81 55 82 46Z" fill="#FBFDFF" />
        {/* Blinking Eyes */}
        <g className="dfa-mascot-eyes">
          <circle cx="44" cy="43" r="3.6" fill="#142034" />
          <circle cx="68" cy="43" r="3.6" fill="#142034" />
          <circle cx="45.2" cy="41.8" r="1.3" fill="#FFFFFF" />
          <circle cx="69.2" cy="41.8" r="1.3" fill="#FFFFFF" />
        </g>
        {/* Nose & smile */}
        <ellipse cx="56" cy="52" rx="3.4" ry="2.4" fill="#142034" />
        <path d="M51 56C53.5 58.2 58.5 58.2 61 56" stroke="#142034" strokeWidth="2.2" strokeLinecap="round" />
      </g>
    </svg>
  );
}

/** Nova the Otter — Curious lab & discovery companion (Deep Navy, Cool White, Gold star). */
function NovaOtterSvg({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 112 112" fill="none" aria-hidden="true">
      <ellipse cx="56" cy="100" rx="25" ry="4.5" fill="#DCE5EE" className="dfa-mascot-shadow" />
      <g className="dfa-mascot-body">
        {/* Small rounded ears */}
        <circle cx="33" cy="30" r="8" fill="#142034" />
        <circle cx="79" cy="30" r="8" fill="#142034" />
        <circle cx="33" cy="30" r="4" fill="#EDF3FF" />
        <circle cx="79" cy="30" r="4" fill="#EDF3FF" />
        {/* Body */}
        <rect x="29" y="26" width="54" height="68" rx="27" fill="#142034" stroke="#142034" strokeWidth="3" />
        {/* Soft white face & tummy */}
        <ellipse cx="56" cy="45" rx="20" ry="15" fill="#EDF3FF" />
        <ellipse cx="56" cy="75" rx="18" ry="17" fill="#FBFDFF" />
        {/* Blinking Eyes */}
        <g className="dfa-mascot-eyes">
          <circle cx="46" cy="41" r="3.6" fill="#142034" />
          <circle cx="66" cy="41" r="3.6" fill="#142034" />
          <circle cx="47.2" cy="39.8" r="1.3" fill="#FFFFFF" />
          <circle cx="67.2" cy="39.8" r="1.3" fill="#FFFFFF" />
        </g>
        {/* Nose & whiskers */}
        <ellipse cx="56" cy="47.5" rx="3.8" ry="2.6" fill="#142034" />
        <path d="M51 52.5C53.5 55 58.5 55 61 52.5" stroke="#142034" strokeWidth="2.2" strokeLinecap="round" />
        <path d="M35 46H41M35 50H41M71 46H77M71 50H77" stroke="#5D6C81" strokeWidth="1.6" strokeLinecap="round" />
        {/* Gleaming Gold Star held in paws */}
        <path
          d="M56 61L59.4 68.4L67.5 69.4L61.5 74.8L63 82.8L56 78.8L49 82.8L50.5 74.8L44.5 69.4L52.6 68.4L56 61Z"
          fill="#F4BF12"
          stroke="#142034"
          strokeWidth="2.2"
          strokeLinejoin="round"
        />
        {/* Little paws gripping star */}
        <circle cx="44" cy="74" r="5.5" fill="#2367D8" stroke="#142034" strokeWidth="2.2" />
        <circle cx="68" cy="74" r="5.5" fill="#2367D8" stroke="#142034" strokeWidth="2.2" />
      </g>
    </svg>
  );
}

/** Bram the Bear — Steady mastery & scholar companion (Navy coat, Emerald vest, Gold badge). */
function BramBearSvg({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 112 112" fill="none" aria-hidden="true">
      <ellipse cx="56" cy="100" rx="26" ry="4.5" fill="#DCE5EE" className="dfa-mascot-shadow" />
      <g className="dfa-mascot-body">
        {/* Round Bear Ears */}
        <circle cx="32" cy="28" r="10" fill="#142034" />
        <circle cx="80" cy="28" r="10" fill="#142034" />
        <circle cx="32" cy="28" r="5" fill="#2367D8" />
        <circle cx="80" cy="28" r="5" fill="#2367D8" />
        {/* Head */}
        <circle cx="56" cy="44" r="24" fill="#142034" />
        {/* Snout */}
        <ellipse cx="56" cy="51" rx="11.5" ry="8.5" fill="#FBFDFF" />
        <ellipse cx="56" cy="48" rx="4" ry="2.8" fill="#142034" />
        <path d="M51.5 53.5C53.8 55.8 58.2 55.8 60.5 53.5" stroke="#142034" strokeWidth="2.2" strokeLinecap="round" />
        {/* Blinking Eyes */}
        <g className="dfa-mascot-eyes">
          <circle cx="45" cy="40" r="3.4" fill="#FFFFFF" />
          <circle cx="67" cy="40" r="3.4" fill="#FFFFFF" />
          <circle cx="45.8" cy="40" r="1.8" fill="#142034" />
          <circle cx="67.8" cy="40" r="1.8" fill="#142034" />
        </g>
        {/* Emerald Scholar Vest Body */}
        <rect x="29" y="61" width="54" height="34" rx="16" fill="#2F9D62" stroke="#142034" strokeWidth="3" />
        {/* V-neck white shirt */}
        <path d="M46 61L56 76L66 61H46Z" fill="#FFFFFF" stroke="#142034" strokeWidth="2" strokeLinejoin="round" />
        {/* Gold Scholar Pin */}
        <circle cx="68" cy="76" r="4.5" fill="#F4BF12" stroke="#142034" strokeWidth="1.8" />
      </g>
    </svg>
  );
}

/** Interactive companion stationed beside each unit along the Winding Path (alternating left/right like Duolingo). */
export function PathCompanionWidget({
  companion,
  side = "left",
  mood = "idle",
  size = 92,
}: {
  companion: CompanionId;
  side?: "left" | "right";
  mood?: MascotMood;
  size?: number;
}) {
  const meta = COMPANION_META[companion];
  const [lineIdx, setLineIdx] = useState(-1);
  const [hopping, setHopping] = useState(false);

  function handleTap() {
    playCompanionChirp();
    setHopping(true);
    setLineIdx((prev) => (prev + 1) % meta.lines.length);
    window.setTimeout(() => setHopping(false), 540);
  }

  return (
    <div className={`dfa-path-companion is-${side}${hopping ? " is-hopping" : ""}`}>
      {lineIdx >= 0 ? (
        <div className="dfa-companion-bubble" role="status">
          <strong>{meta.name}</strong>
          <span>{meta.lines[lineIdx]}</span>
        </div>
      ) : null}
      <button
        type="button"
        className="dfa-companion-btn"
        onClick={handleTap}
        aria-label={`${meta.name} (${meta.role}) — tap for encouragement`}
        title={`Tap ${meta.name}!`}
      >
        {companion === "kinder" ? (
          <KinderMascot mood={hopping ? "celebrating" : mood} size={size} prop="star" />
        ) : companion === "pip" ? (
          <PipOwlSvg size={size} />
        ) : companion === "atlas" ? (
          <AtlasFoxSvg size={size} />
        ) : companion === "nova" ? (
          <NovaOtterSvg size={size} />
        ) : (
          <BramBearSvg size={size} />
        )}
        <span className="dfa-companion-tag">{meta.name}</span>
      </button>
    </div>
  );
}

/** Learner-facing avatar that upgrades the flat gray default circle into living Kinder,
 *  while honoring any custom uploaded photo or chosen preset avatar.
 */
export function LearnTutorAvatar({
  preset,
  avatarUrl,
  name,
  size = "md",
  mood = "idle",
  interactive = false,
}: {
  preset?: string | null;
  avatarUrl?: string | null;
  name?: string;
  size?: "sm" | "md" | "lg" | "xl";
  mood?: MascotMood;
  interactive?: boolean;
}) {
  const cleanedUrl = (avatarUrl ?? "").trim();
  const normalizedPreset = (preset ?? "").trim();
  const isDefaultCircle = !cleanedUrl && (!normalizedPreset || normalizedPreset === "default_circle");

  if (isDefaultCircle) {
    const px = size === "sm" ? 30 : size === "md" ? 44 : size === "lg" ? 68 : 92;
    return <KinderMascot mood={mood} size={px} interactive={interactive} />;
  }

  return <TutorAvatar preset={preset} avatarUrl={avatarUrl} name={name} size={size} />;
}
