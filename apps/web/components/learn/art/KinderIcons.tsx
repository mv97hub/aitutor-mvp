"use client";

/** Crisp multi-tone geometric vector icons locked strictly to the Kinder Investor Deck palette:
 *  Deep Navy #142034 · Cobalt Blue #2367D8 · Emerald Green #2F9D62 · Kinder Gold #F4BF12 · Cool White #FBFDFF
 */

type IconProps = {
  size?: number;
  className?: string;
};

export function CrownIcon({ size = 24, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
      <path
        d="M5 23.5L3.5 10.5L10.5 15.5L16 7L21.5 15.5L28.5 10.5L27 23.5C27 24.6 26.1 25.5 25 25.5H7C5.9 25.5 5 24.6 5 23.5Z"
        fill="#F4BF12"
        stroke="#142034"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      <path d="M7.5 21.5H24.5" stroke="#8C6400" strokeWidth="2" strokeLinecap="round" />
      <path d="M11 16L16 9.5L18.5 13.5" stroke="#FEF9E7" strokeWidth="1.6" strokeLinecap="round" opacity="0.85" />
      <circle cx="16" cy="18" r="1.8" fill="#2367D8" />
      <circle cx="10.5" cy="18.8" r="1.3" fill="#2F9D62" />
      <circle cx="21.5" cy="18.8" r="1.3" fill="#2F9D62" />
    </svg>
  );
}

export function SilverMedalIcon({ size = 24, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
      <path d="M10 4H15L16 12H12L10 4Z" fill="#2367D8" stroke="#142034" strokeWidth="1.8" strokeLinejoin="round" />
      <path d="M22 4H17L16 12H20L22 4Z" fill="#142034" stroke="#142034" strokeWidth="1.8" strokeLinejoin="round" />
      <circle cx="16" cy="19.5" r="8.5" fill="#EDF3FF" stroke="#142034" strokeWidth="2" />
      <circle cx="16" cy="19.5" r="5.5" fill="#DCE5EE" stroke="#2367D8" strokeWidth="1.5" />
      <path d="M13.5 19.6L15.3 21.4L18.8 17.6" stroke="#2F9D62" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function CompassIcon({ size = 24, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
      <circle cx="16" cy="16" r="12" fill="#EDF3FF" stroke="#142034" strokeWidth="2" />
      <circle cx="16" cy="16" r="8.5" fill="#FFFFFF" stroke="#C6D4E3" strokeWidth="1.4" />
      <path d="M20.5 11.5L17.8 17.8L11.5 20.5L14.2 14.2L20.5 11.5Z" fill="#2367D8" stroke="#142034" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M20.5 11.5L17.8 17.8L14.2 14.2L20.5 11.5Z" fill="#F4BF12" />
      <circle cx="16" cy="16" r="1.5" fill="#142034" />
    </svg>
  );
}

export function TrophyIcon({ size = 24, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
      <path d="M9 7H5.5C5.5 12 7 15 10.5 15.5" stroke="#142034" strokeWidth="2" strokeLinecap="round" />
      <path d="M23 7H26.5C26.5 12 25 15 21.5 15.5" stroke="#142034" strokeWidth="2" strokeLinecap="round" />
      <path
        d="M9 5.5H23V13C23 17.2 19.9 20.5 16 20.5C12.1 20.5 9 17.2 9 13V5.5Z"
        fill="#F4BF12"
        stroke="#142034"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      <path d="M12.5 8.5V13C12.5 14.8 13.5 16.3 15 17" stroke="#FEF9E7" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M16 20.5V25" stroke="#142034" strokeWidth="2.2" strokeLinecap="round" />
      <rect x="10.5" y="24.5" width="11" height="3.2" rx="1.6" fill="#2367D8" stroke="#142034" strokeWidth="1.8" />
    </svg>
  );
}

export function BoltIcon({ size = 24, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
      <path
        d="M17.8 4L7.5 17.2H15.2L13.8 28L24.5 14.5H16.8L17.8 4Z"
        fill="#F4BF12"
        stroke="#142034"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      <path d="M16.2 8.2L11.5 14.5" stroke="#FEF9E7" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export function LockIcon({ size = 24, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
      <path
        d="M11 14V10.5C11 7.7 13.2 5.5 16 5.5C18.8 5.5 21 7.7 21 10.5V14"
        stroke="#5D6C81"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <rect x="7.5" y="13.5" width="17" height="13" rx="3.5" fill="#DCE5EE" stroke="#5D6C81" strokeWidth="2" />
      <circle cx="16" cy="19.2" r="2" fill="#5D6C81" />
      <path d="M16 21.2V23.2" stroke="#5D6C81" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function StarIcon({ size = 20, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" className={className} aria-hidden="true">
      <path
        d="M14 3.2L17.2 9.7L24.4 10.7L19.2 15.7L20.5 22.8L14 19.4L7.5 22.8L8.8 15.7L3.6 10.7L10.8 9.7L14 3.2Z"
        fill="#F4BF12"
        stroke="#142034"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path d="M14 6.5L15.6 10.2" stroke="#FEF9E7" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

export function SparkIcon({ size = 20, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" className={className} aria-hidden="true">
      <path
        d="M13 3L15.6 10.4L23 13L15.6 15.6L13 23L10.4 15.6L3 13L10.4 10.4L13 3Z"
        fill="#F4BF12"
        stroke="#142034"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
      <path
        d="M22.2 4.5L23.2 7.2L25.9 8.2L23.2 9.2L22.2 11.9L21.2 9.2L18.5 8.2L21.2 7.2L22.2 4.5Z"
        fill="#2367D8"
      />
    </svg>
  );
}

export function FlameIcon({ size = 22, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" className={`dfa-icon-flame ${className}`.trim()} aria-hidden="true">
      <path
        d="M14.5 3.2C14.5 3.2 21.5 8.6 21.5 15.8C21.5 20.6 18.2 24.4 14 24.4C9.8 24.4 6.5 20.6 6.5 15.8C6.5 12.6 8.2 9.9 9.7 8.4C9.7 10.4 11 11.6 11 11.6C11 8.4 12.6 5.2 14.5 3.2Z"
        fill="#F4BF12"
        stroke="#142034"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path
        d="M14 12.8C14 12.8 17.5 15.5 17.5 18.8C17.5 21 15.9 22.6 14 22.6C12.1 22.6 10.5 21 10.5 18.8C10.5 16.4 12.6 14.2 14 12.8Z"
        fill="#FEF9E7"
      />
    </svg>
  );
}

export function ShieldIcon({ size = 22, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" className={className} aria-hidden="true">
      <path
        d="M14 3.2L22.5 6.8V13.8C22.5 19.3 18.9 23.4 14 25.2C9.1 23.4 5.5 19.3 5.5 13.8V6.8L14 3.2Z"
        fill="#2367D8"
        stroke="#142034"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path
        d="M14 5.8L20 8.4V13.8C20 17.9 17.5 21 14 22.5V5.8Z"
        fill="#EDF3FF"
        opacity="0.32"
      />
      <path d="M10.8 14L13 16.2L17.4 11.6" stroke="#FFFFFF" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function ChestIcon({ size = 40, open = false, className = "" }: IconProps & { open?: boolean }) {
  return (
    <svg width={size} height={size} viewBox="0 0 44 44" fill="none" className={`dfa-icon-chest ${open ? "is-open" : ""} ${className}`.trim()} aria-hidden="true">
      {/* Glow burst when open */}
      {open ? (
        <>
          <path d="M22 4L23.5 9L28 10.5L23.5 12L22 17L20.5 12L16 10.5L20.5 9L22 4Z" fill="#F4BF12" />
          <circle cx="11" cy="11" r="2.2" fill="#2367D8" />
          <circle cx="33" cy="10" r="2.2" fill="#2F9D62" />
        </>
      ) : null}
      {/* Chest Base */}
      <rect x="6" y="20" width="32" height="17" rx="4" fill="#2367D8" stroke="#142034" strokeWidth="2.2" />
      <rect x="10" y="20" width="4" height="17" fill="#F4BF12" stroke="#142034" strokeWidth="1.5" />
      <rect x="30" y="20" width="4" height="17" fill="#F4BF12" stroke="#142034" strokeWidth="1.5" />
      {/* Chest Lid */}
      <g className="dfa-chest-lid" style={{ transformOrigin: "22px 20px" }}>
        <path
          d={open ? "M6 17C6 11 10 8 15 8H29C34 8 38 11 38 17H6Z" : "M6 20C6 14.5 9.8 11 14.5 11H29.5C34.2 11 38 14.5 38 20H6Z"}
          fill="#142034"
          stroke="#142034"
          strokeWidth="2.2"
          strokeLinejoin="round"
        />
        <path
          d={open ? "M11 10.5H33" : "M11 14.5H33"}
          stroke="#2367D8"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
      </g>
      {/* Gold Clasp */}
      <rect x="18.5" y="18" width="7" height="8" rx="2" fill="#F4BF12" stroke="#142034" strokeWidth="1.8" />
      <circle cx="22" cy="22" r="1.4" fill="#142034" />
    </svg>
  );
}

export function GuidebookIcon({ size = 20, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" className={className} aria-hidden="true">
      <path
        d="M4.5 7.5C4.5 6.4 5.4 5.5 6.5 5.5H12.5C13.6 5.5 14 6.4 14 7.5V22C13 21 11.4 20.5 9.5 20.5H6.5C5.4 20.5 4.5 19.6 4.5 18.5V7.5Z"
        fill="#FFFFFF"
        stroke="currentColor"
        strokeWidth="1.9"
        strokeLinejoin="round"
      />
      <path
        d="M23.5 7.5C23.5 6.4 22.6 5.5 21.5 5.5H15.5C14.4 5.5 14 6.4 14 7.5V22C15 21 16.6 20.5 18.5 20.5H21.5C22.6 20.5 23.5 19.6 23.5 18.5V7.5Z"
        fill="#EDF3FF"
        stroke="currentColor"
        strokeWidth="1.9"
        strokeLinejoin="round"
      />
      <path d="M18.5 5.5V12L20.2 10.6L21.9 12V5.5" fill="#F4BF12" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" />
    </svg>
  );
}

export function RocketIcon({ size = 20, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" className={className} aria-hidden="true">
      <path
        d="M19.5 4.5C15.5 5 11.8 7.5 9.5 11.5L16.5 18.5C20.5 16.2 23 12.5 23.5 8.5C23.6 6.2 21.8 4.4 19.5 4.5Z"
        fill="#FFFFFF"
        stroke="currentColor"
        strokeWidth="1.9"
        strokeLinejoin="round"
      />
      <circle cx="17.5" cy="10.5" r="2.1" fill="#F4BF12" stroke="currentColor" strokeWidth="1.4" />
      <path d="M9.5 11.5L5.5 12.5L8.2 16" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M16.5 18.5L15.5 22.5L12 19.8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M9.5 18.5C7.8 19.5 6.8 21.2 6.5 23C8.3 22.7 10 21.7 11 20" fill="#F4BF12" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
    </svg>
  );
}

export function WorkshopIcon({ size = 20, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" className={className} aria-hidden="true">
      <circle cx="14" cy="14" r="10" fill="#EDF3FF" stroke="#142034" strokeWidth="1.8" />
      <circle cx="10.5" cy="11" r="1.9" fill="#2367D8" />
      <circle cx="16.5" cy="9.8" r="1.9" fill="#F4BF12" />
      <circle cx="18.2" cy="15.2" r="1.9" fill="#2F9D62" />
      <circle cx="11.5" cy="17.2" r="1.9" fill="#142034" />
    </svg>
  );
}

export function FamilyIcon({ size = 20, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" fill="none" className={className} aria-hidden="true">
      <path d="M4.5 13L14 5L23.5 13" stroke="#142034" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M7.5 11.5V22.5H20.5V11.5" fill="#EDF3FF" stroke="#142034" strokeWidth="1.9" strokeLinejoin="round" />
      <rect x="11.8" y="15.5" width="4.4" height="7" rx="1.2" fill="#2367D8" />
      <circle cx="14" cy="11.3" r="1.7" fill="#F4BF12" />
    </svg>
  );
}

export function QuestTierIcon({ tier, size = 18, className = "" }: IconProps & { tier: "bronze" | "silver" | "gold" }) {
  const fill = tier === "gold" ? "#F4BF12" : tier === "silver" ? "#DCE5EE" : "#2367D8";
  const inner = tier === "gold" ? "#FEF9E7" : tier === "silver" ? "#FFFFFF" : "#EDF3FF";
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9" fill={fill} stroke="#142034" strokeWidth="1.8" />
      <path
        d="M12 6.8L13.5 10L17 10.5L14.5 12.9L15.1 16.4L12 14.7L8.9 16.4L9.5 12.9L7 10.5L10.5 10L12 6.8Z"
        fill={inner}
      />
    </svg>
  );
}

export function CheckBadgeIcon({ size = 18, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9.5" fill="#2F9D62" stroke="#142034" strokeWidth="1.6" />
      <path d="M8.2 12.2L10.8 14.8L16 9.4" stroke="#FFFFFF" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function TargetIcon({ size = 18, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9" fill="#EDF3FF" stroke="currentColor" strokeWidth="1.8" />
      <circle cx="12" cy="12" r="5" fill="#FFFFFF" stroke="#2367D8" strokeWidth="1.8" />
      <circle cx="12" cy="12" r="2.1" fill="#F4BF12" />
    </svg>
  );
}

export function ScrollIcon({ size = 18, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <rect x="5" y="3.5" width="14" height="17" rx="3" fill="#EDF3FF" stroke="#142034" strokeWidth="1.8" />
      <path d="M8.5 8.5H15.5M8.5 12H15.5M8.5 15.5H13" stroke="#2367D8" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export function IdeaIcon({ size = 18, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path
        d="M12 3.5C8.5 3.5 6 6.1 6 9.3C6 11.4 7.1 13.1 8.8 14.3C9.2 14.6 9.5 15.2 9.5 15.8V16.5H14.5V15.8C14.5 15.2 14.8 14.6 15.2 14.3C16.9 13.1 18 11.4 18 9.3C18 6.1 15.5 3.5 12 3.5Z"
        fill="#F4BF12"
        stroke="#142034"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path d="M9.8 19.5H14.2" stroke="#142034" strokeWidth="1.9" strokeLinecap="round" />
    </svg>
  );
}

export function WarningIcon({ size = 18, className = "" }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path
        d="M12 3.8L21 19.5H3L12 3.8Z"
        fill="#FEF9E7"
        stroke="#8C6400"
        strokeWidth="1.9"
        strokeLinejoin="round"
      />
      <path d="M12 9.5V14" stroke="#8C6400" strokeWidth="2" strokeLinecap="round" />
      <circle cx="12" cy="16.7" r="1.1" fill="#8C6400" />
    </svg>
  );
}

export function SoundIcon({ muted, size = 18, className = "" }: IconProps & { muted: boolean }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path
        d="M4.5 9.5H8.5L13.5 5.5V18.5L8.5 14.5H4.5V9.5Z"
        fill={muted ? "#DCE5EE" : "#EDF3FF"}
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      {muted ? (
        <path d="M16.5 9.5L21 14M21 9.5L16.5 14" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      ) : (
        <>
          <path d="M16.5 9.2C17.6 10.3 17.6 13.7 16.5 14.8" stroke="#2367D8" strokeWidth="1.9" strokeLinecap="round" />
          <path d="M19 6.8C21.2 9.2 21.2 14.8 19 17.2" stroke="#2367D8" strokeWidth="1.9" strokeLinecap="round" />
        </>
      )}
    </svg>
  );
}
