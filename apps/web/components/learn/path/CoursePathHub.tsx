"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { BrandMark } from "@/components/BrandMark";
import { TutorAvatar } from "@/components/TutorAvatar";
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
    const nodes = sectionRefs.current.filter((el): el is HTMLElement => el !== null);
    if (nodes.length === 0 || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (!visible) return;
        const idx = Number(visible.target.getAttribute("data-unit-index") || "0");
        if (Number.isFinite(idx)) setActiveUnitIdx(idx);
      },
      { threshold: [0.25, 0.55] },
    );
    nodes.forEach((node) => observer.observe(node));
    return () => observer.disconnect();
  }, [pathUnits.length]);

  useEffect(() => {
    if (!frontierId || typeof document === "undefined") return;
    const el = document.querySelector(`[data-stone-id="${frontierId}"]`);
    if (el instanceof HTMLElement && typeof el.scrollIntoView === "function") {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [frontierId]);

  const stickyUnit = pathUnits[activeUnitIdx] ?? pathUnits[0] ?? null;
  const warmups = progress.warmups ?? [];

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
          <div>
            <h1>{progress.title}</h1>
            <p className="learn-quiet">
              {progress.completed_count ?? 0} of {progress.total_count ?? progress.total} Stages Complete ·{" "}
              {progress.completion_percent ?? progress.percent}%
            </p>
          </div>
        </div>
        <div className="dfa-path-topbar-right">
          <span className="learn-stars">★ {progress.stars ?? 0}</span>
          <span className="learn-pill">👑 {progress.crown_topic_count ?? 0}</span>
          <span className="learn-tutor-chip">
            <TutorAvatar preset={tutor.avatar_preset} avatarUrl={tutor.avatar_url} name={tutor.name} size="sm" />
            <strong>{tutor.name || "Tutor"}</strong>
          </span>
        </div>
      </header>

      {habitsBanner ?? <LearnerHabitBar studentId={studentId} onCosmeticsChange={setUnlockedCosmetics} />}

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
              <span>
                🏋️ <strong>{warmups.length} Memory Boost{warmups.length === 1 ? "" : "s"} Ready</strong> — recharge decaying ideas in 2 minutes!
              </span>
              <button type="button" className="learn-btn primary" onClick={() => setShowWarmupDrawer(true)}>
                Boost Memory →
              </button>
            </div>
          )}
        </section>
      ) : null}

      {stickyUnit ? (
        <div className={`dfa-sticky-unit-banner palette-${stickyUnit.theme_palette}`}>
          <div>
            <p className="eyebrow">
              Unit {stickyUnit.unit_index + 1} of {pathUnits.length} · {stickyUnit.completed_stones}/{stickyUnit.total_stones} Stages
            </p>
            <h2>{stickyUnit.title}</h2>
            {stickyUnit.can_do_statements[0] ? (
              <p className="dfa-sticky-cando">🎯 {stickyUnit.can_do_statements[0]}</p>
            ) : null}
          </div>
          <button type="button" className="dfa-guidebook-btn" onClick={() => setGuidebookUnit(stickyUnit)}>
            📖 Guidebook
          </button>
        </div>
      ) : null}

      <div className="dfa-winding-trail">
        {pathUnits.map((unit, uIdx) => (
          <section
            key={unit.unit_id}
            ref={(el) => {
              sectionRefs.current[uIdx] = el;
            }}
            data-unit-index={uIdx}
            className={`dfa-unit-section palette-${unit.theme_palette}`}
            aria-label={unit.title}
          >
            <header className="dfa-unit-card-head">
              <div>
                <span className="eyebrow">Unit {uIdx + 1}</span>
                <h3>{unit.title}</h3>
                {unit.description ? <p>{unit.description}</p> : null}
              </div>
              <div className="dfa-unit-card-actions">
                <button type="button" className="learn-btn" onClick={() => setGuidebookUnit(unit)}>
                  📖 Guidebook
                </button>
                {unit.jump_here_eligible ? (
                  <button type="button" className="learn-btn primary dfa-jump-btn" onClick={() => setJumpUnit(unit)}>
                    🚀 JUMP HERE?
                  </button>
                ) : null}
              </div>
            </header>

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
                const svgHeight = Math.max(160, (unit.stones.length - 1) * 182 + 120);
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
          </section>
        ))}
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
