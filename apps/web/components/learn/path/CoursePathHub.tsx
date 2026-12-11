"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { BrandMark } from "@/components/BrandMark";
import {
  LearnTutorAvatar,
  PathCompanionWidget,
  companionForUnit,
} from "@/components/learn/art/KinderCharacters";
import {
  BoltIcon,
  CrownIcon,
  GuidebookIcon,
  RocketIcon,
  StarIcon,
  TargetIcon,
} from "@/components/learn/art/KinderIcons";
import { SoundToggleButton } from "@/components/learn/art/SoundToggleButton";
import { MemoryWarmupCard } from "@/components/learn/MemoryWarmupCard";
import { LearnerHabitBar } from "@/components/learn/habits/LearnerHabitBar";
import { PathStoneNode } from "@/components/learn/path/PathStoneNode";
import { UnitGuidebookDrawer } from "@/components/learn/path/UnitGuidebookDrawer";
import { UnitJumpModal } from "@/components/learn/path/UnitJumpModal";
import type { KcPathStone, KcPathUnit, KcProgress } from "@/lib/kc";
import {
  activeCosmeticClasses,
  blindExamHref,
  buildWindingTrailSegments,
  findFrontierStoneId,
  learnStagePath,
  stoneHorizontalOffsetPx,
} from "@/lib/learn";
import { playTap } from "@/lib/learn-sound";
import type { TutorProfile } from "@/lib/types";

export function CoursePathHub({
  studentId,
  courseId,
  progress,
  tutor,
  basePath = "/learn",
  habitsBanner = null,
}: {
  studentId: string;
  courseId: string;
  progress: KcProgress;
  tutor: TutorProfile;
  basePath?: string;
  habitsBanner?: React.ReactNode;
}) {
  const router = useRouter();
  const pathUnits: KcPathUnit[] = useMemo(() => progress.path_units ?? [], [progress.path_units]);
  const frontierId = useMemo(() => findFrontierStoneId(pathUnits), [pathUnits]);

  const [activeUnitIdx, setActiveUnitIdx] = useState(0);
  const [guidebookUnit, setGuidebookUnit] = useState<KcPathUnit | null>(null);
  const [jumpUnit, setJumpUnit] = useState<KcPathUnit | null>(null);
  const [showWarmupDrawer, setShowWarmupDrawer] = useState(false);
  const [unlockedCosmetics, setUnlockedCosmetics] = useState<string[]>([]);
  const cosmetics = activeCosmeticClasses(unlockedCosmetics);
  const sectionRefs = useRef<(HTMLElement | null)[]>([]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    function syncActiveUnit() {
      const nodes = sectionRefs.current.filter((el): el is HTMLElement => el !== null);
      if (nodes.length === 0) return;
      let chosen = 0;
      for (const node of nodes) {
        const rect = node.getBoundingClientRect();
        const idx = Number(node.getAttribute("data-unit-index") || "0");
        if (rect.top <= 160 && Number.isFinite(idx)) {
          chosen = idx;
        }
      }
      setActiveUnitIdx(chosen);
    }
    syncActiveUnit();
    window.addEventListener("scroll", syncActiveUnit, { passive: true });
    return () => window.removeEventListener("scroll", syncActiveUnit);
  }, [pathUnits.length]);

  useEffect(() => {
    if (!frontierId || typeof document === "undefined" || typeof window === "undefined") return;
    // Stay cleanly at top of page when the learner's frontier is in Unit 1 (no jarring jump or sticky overlap);
    // smoothly scroll into view once the learner advances into Unit 2+.
    const inFirstUnit = pathUnits[0]?.stones.some((s) => s.id === frontierId) ?? false;
    if (inFirstUnit) return;
    const el = document.querySelector(`[data-stone-id="${frontierId}"]`);
    if (el instanceof HTMLElement && typeof el.scrollIntoView === "function") {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [frontierId, pathUnits]);

  const stickyUnit = pathUnits[activeUnitIdx] ?? pathUnits[0] ?? null;
  const warmups = progress.warmups ?? [];
  const pctComplete = progress.completion_percent ?? progress.percent ?? 0;

  function activateStone(stone: KcPathStone) {
    if (stone.stone_type === "pre_exam") {
      router.push(blindExamHref(basePath, studentId, courseId, "pre"));
      return;
    }
    if (stone.stone_type === "post_exam") {
      router.push(blindExamHref(basePath, studentId, courseId, "post"));
      return;
    }
    if (stone.kc_id) {
      router.push(learnStagePath(basePath, studentId, courseId, stone.kc_id));
    }
  }

  let globalStoneIndex = 0;

  return (
    <main className={`dfa-path-shell${cosmetics.pathTrailClass ? ` ${cosmetics.pathTrailClass}` : ""}`}>
      <header className="dfa-path-topbar">
        <div className="dfa-path-topbar-left">
          <BrandMark />
          <Link href={`${basePath}/${studentId}`} className="learn-back">
            ← My Courses
          </Link>
          <div className="dfa-path-title-block">
            <h1>{progress.title}</h1>
            <div className="dfa-topbar-progress-row">
              <div className="dfa-mini-track" aria-hidden="true">
                <span style={{ width: `${Math.min(100, Math.max(0, pctComplete))}%` }} />
              </div>
              <p className="learn-quiet">
                {progress.completed_count ?? 0} of {progress.total_count ?? progress.total} Stages Complete · {pctComplete}%
              </p>
            </div>
          </div>
        </div>
        <div className="dfa-path-topbar-right">
          <span className="learn-stars">
            <StarIcon size={17} />
            <span>{progress.stars ?? 0}</span>
          </span>
          <span className="learn-pill dfa-crown-pill">
            <CrownIcon size={17} />
            <span>{progress.crown_topic_count ?? 0}</span>
          </span>
          <SoundToggleButton compact />
          <span className="learn-tutor-chip">
            <LearnTutorAvatar
              preset={tutor.avatar_preset}
              avatarUrl={tutor.avatar_url}
              name={tutor.name}
              size="sm"
            />
            <strong>{tutor.name === "Default" ? "Kinder" : tutor.name || "Kinder"}</strong>
          </span>
        </div>
      </header>

      <div className="dfa-path-layout">
        {/* Main Winding Path Column — immediately visible above the fold */}
        <div className="dfa-path-main">
          {stickyUnit ? (
            <div className={`dfa-sticky-unit-banner palette-${stickyUnit.theme_palette}`}>
              <div>
                <p className="eyebrow">
                  Unit {stickyUnit.unit_index + 1} of {pathUnits.length} · {stickyUnit.completed_stones}/{stickyUnit.total_stones} Stages
                </p>
                <h2>{stickyUnit.title}</h2>
                {stickyUnit.can_do_statements[0] ? (
                  <p className="dfa-sticky-cando">
                    <TargetIcon size={16} />
                    <span>{stickyUnit.can_do_statements[0]}</span>
                  </p>
                ) : null}
              </div>
              <button
                type="button"
                className="dfa-guidebook-btn"
                onClick={() => {
                  playTap();
                  setGuidebookUnit(stickyUnit);
                }}
              >
                <GuidebookIcon size={18} />
                <span>Guidebook</span>
              </button>
            </div>
          ) : null}

          <div className="dfa-winding-trail">
            {pathUnits.map((unit, uIdx) => {
              const unitCompanion = companionForUnit(uIdx);
              const companionSide = uIdx % 2 === 0 ? "right" : "left";
              const isUnitComplete = unit.total_stones > 0 && unit.completed_stones >= unit.total_stones;
              return (
                <section
                  key={unit.unit_id}
                  ref={(el) => {
                    sectionRefs.current[uIdx] = el;
                  }}
                  data-unit-index={uIdx}
                  className={`dfa-unit-section palette-${unit.theme_palette}`}
                  aria-label={unit.title}
                >
                  {uIdx > 0 || unit.jump_here_eligible || unit.description ? (
                    <header className={`dfa-unit-card-head${uIdx === 0 ? " is-compact" : ""}`}>
                      <div>
                        {uIdx > 0 ? (
                          <>
                            <span className="eyebrow">
                              Unit {uIdx + 1} · {unit.completed_stones}/{unit.total_stones} Stages
                            </span>
                            <h3>{unit.title}</h3>
                          </>
                        ) : null}
                        {unit.description ? <p className="dfa-unit-desc">{unit.description}</p> : null}
                      </div>
                      {uIdx > 0 || unit.jump_here_eligible ? (
                        <div className="dfa-unit-card-actions">
                          {uIdx > 0 ? (
                            <button
                              type="button"
                              className="learn-btn"
                              onClick={() => {
                                playTap();
                                setGuidebookUnit(unit);
                              }}
                            >
                              <GuidebookIcon size={16} />
                              <span>Guidebook</span>
                            </button>
                          ) : null}
                          {unit.jump_here_eligible ? (
                            <button
                              type="button"
                              className="learn-btn primary dfa-jump-btn"
                              onClick={() => {
                                playTap();
                                setJumpUnit(unit);
                              }}
                            >
                              <RocketIcon size={16} />
                              <span>JUMP HERE?</span>
                            </button>
                          ) : null}
                        </div>
                      ) : null}
                    </header>
                  ) : null}

                  <div className="dfa-stones-stage">
                    <PathCompanionWidget
                      companion={unitCompanion}
                      side={companionSide}
                      mood={isUnitComplete ? "celebrating" : "idle"}
                      size={106}
                    />

                    <div className="dfa-stones-column">
                      {(() => {
                        const startIdx = globalStoneIndex;
                        const stoneMeta = unit.stones.map((stone, idx) => ({
                          stone,
                          offset: stoneHorizontalOffsetPx(startIdx + idx),
                          completed: stone.status === "completed",
                        }));
                        globalStoneIndex += unit.stones.length;
                        const segments = buildWindingTrailSegments(
                          stoneMeta.map((m) => ({ offsetPx: m.offset, completed: m.completed })),
                        );
                        const svgHeight = Math.max(170, (unit.stones.length - 1) * 182 + 128);
                        return (
                          <>
                            {segments.length > 0 ? (
                              <svg
                                className="dfa-trail-svg"
                                viewBox={`0 0 320 ${svgHeight}`}
                                width={320}
                                height={svgHeight}
                                aria-hidden="true"
                              >
                                {segments.map((seg, sIdx) => (
                                  <path
                                    key={sIdx}
                                    d={seg.d}
                                    className={`dfa-trail-curve${seg.completed ? " is-complete" : ""}`}
                                  />
                                ))}
                              </svg>
                            ) : null}
                            {stoneMeta.map(({ stone, offset }) => (
                              <PathStoneNode
                                key={stone.id}
                                stone={stone}
                                offsetPx={offset}
                                isFrontier={stone.id === frontierId}
                                tutor={tutor}
                                onActivate={() => activateStone(stone)}
                                onWarmup={stone.needs_warmup ? () => setShowWarmupDrawer(true) : undefined}
                              />
                            ))}
                          </>
                        );
                      })()}
                    </div>
                  </div>
                </section>
              );
            })}
          </div>
        </div>

        {/* Sticky Right Companion Rail (Duolingo-style stats, Overnight Chest, Daily Quests, Co-Op, Memory Boost) */}
        <aside className="dfa-path-rail" aria-label="Quests, rhythm, and memory boosts">
          {warmups.length > 0 ? (
            <section className="dfa-path-warmup-wrap">
              {showWarmupDrawer ? (
                <MemoryWarmupCard
                  studentId={studentId}
                  courseId={courseId}
                  warmups={warmups}
                  defaultExpanded
                  onAllComplete={() => setShowWarmupDrawer(false)}
                />
              ) : (
                <div className="dfa-warmup-strip">
                  <div className="dfa-warmup-copy">
                    <span className="dfa-icon-badge is-gold">
                      <BoltIcon size={18} />
                    </span>
                    <div>
                      <strong>
                        {warmups.length} Memory Boost{warmups.length === 1 ? "" : "s"} Ready
                      </strong>
                      <p className="learn-quiet">Recharge decaying ideas in 2 minutes.</p>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="learn-btn primary"
                    onClick={() => {
                      playTap();
                      setShowWarmupDrawer(true);
                    }}
                  >
                    Boost Memory →
                  </button>
                </div>
              )}
            </section>
          ) : null}

          {habitsBanner ?? (
            <LearnerHabitBar
              studentId={studentId}
              variant="rail"
              onCosmeticsChange={setUnlockedCosmetics}
            />
          )}
        </aside>
      </div>

      {guidebookUnit ? <UnitGuidebookDrawer unit={guidebookUnit} onClose={() => setGuidebookUnit(null)} /> : null}
      {jumpUnit ? (
        <UnitJumpModal
          studentId={studentId}
          courseId={courseId}
          unitIndex={jumpUnit.unit_index}
          unitTitle={jumpUnit.title}
          onClose={() => setJumpUnit(null)}
          onCompleted={(kcId) => {
            setJumpUnit(null);
            router.refresh();
            if (kcId) {
              router.push(learnStagePath(basePath, studentId, courseId, kcId));
            }
          }}
        />
      ) : null}
    </main>
  );
}
