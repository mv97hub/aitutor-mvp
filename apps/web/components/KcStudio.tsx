"use client";

import { useEffect, useState } from "react";

import { CreatorDebugButton, CreatorDebugShell } from "@/components/CreatorDebug";
import { KcBanner } from "@/components/KcBanner";
import { KcCourseHistory } from "@/components/KcCourseHistory";
import { KcCourseList } from "@/components/KcCourseList";
import { KcCourseSettings } from "@/components/KcIntakeForm";
import { NetworkMap } from "@/components/KcNetwork";
import { KcNewCourse } from "@/components/KcNewCourse";
import { KcCourseChat } from "@/components/KcCourseChat";
import { KcCourseTransfer } from "@/components/KcCourseTransfer";
import { KcMobileCreatorChrome } from "@/components/KcMobileCreatorChrome";
import { KcMobileCreatorRemember } from "@/components/KcMobileCreatorRemember";
import { KcPipelinePanel } from "@/components/KcPipeline";
import { KcGoalsDraft } from "@/components/KcGoalsDraft";
import { KcGoalsEditor } from "@/components/KcGoalsEditor";
import { KcMapsPanel } from "@/components/KcMapsPanel";
import { KcReadyProblems } from "@/components/KcReadyProblems";
import { KcStudioActions } from "@/components/KcStudioActions";
import type { GroupedReadyProblems } from "@/lib/kc-ready-problems";
import { KcStructureList } from "@/components/KcStructureList";
import { PASTE_OVERRIDE_NOTE, intakeCutNotes, pasteOverridesDepth, pastedCurriculumCount } from "@/lib/kc-curriculum";
import { courseStatus } from "@/lib/kc-course-status";
import {
  MOBILE_STUDIO_RESUME_KEY,
  resumeCookie,
  serializeResume,
  studioResumeFromQuery,
} from "@/lib/kc-creator-resume";
import { studioHref, type CreatorSurface } from "@/lib/kc-creator-surface";
import type { GoalsDraftLesson } from "@/lib/kc-goals-draft";
import { studioMobileProgress } from "@/lib/kc-mobile-progress";
import {
  defaultAiOpen,
  defaultStudioPane,
  lessonNeighbors,
  lessonOrder,
  pipelineUnfinished,
  studioPaneOf,
  workPanelOf,
  type StudioPane,
} from "@/lib/kc-studio-layout";
import type { KcCourse, KcNetwork, KcPipeline, KcStructure } from "@/lib/kc";
import type { PromptTurn } from "@/lib/kc-prompt-log";

export function KcStudio({
  initialCourses,
  initialCourse,
  initialStructure,
  initialNetwork,
  initialPipeline,
  initialModel,
  initialError,
  promptScope,
  promptTurn,
  mode = "wizard",
  selectedLessonId = null,
  autoDraft = false,
  readyGroups = null,
  goalsLessons = null,
  surface = "desktop",
  panel: panelQuery = null,
  pane: paneQuery = null,
}: {
  initialCourses: KcCourse[];
  initialCourse: KcCourse | null;
  initialStructure: KcStructure | null;
  initialNetwork: KcNetwork | null;
  initialPipeline: KcPipeline | null;
  initialModel: string;
  initialError: string | null;
  promptScope: string;
  promptTurn: PromptTurn | null;
  mode?: "wizard" | "chat";
  selectedLessonId?: string | null;
  autoDraft?: boolean;
  readyGroups?: GroupedReadyProblems | null;
  goalsLessons?: GoalsDraftLesson[] | null;
  surface?: CreatorSurface;
  panel?: string | null;
  pane?: string | null;
}) {
  const mobile = surface === "mobile";
  const course = initialCourse;
  const order = course?.components.map((item) => item.id) ?? [];
  const componentCount = initialStructure?.groups.reduce((sum, group) => sum + group.components.length, 0) ?? 0;
  const syllabus = [course?.intake.standard_text, course?.intake.source_text].filter(Boolean).join("\n");
  const pasteNote =
    course &&
    pasteOverridesDepth(
      course.intake.depth,
      pastedCurriculumCount(course.intake.standard_text, course.intake.source_text, {
        depth: course.intake.depth,
        alignSyllabus: Boolean(course.intake.align_syllabus),
      }),
    )
      ? PASTE_OVERRIDE_NOTE
      : "";
  const cutNotes = course ? intakeCutNotes(course.intake) : [];
  const work = workPanelOf({ kc: selectedLessonId, panel: panelQuery });
  const ids = lessonOrder(initialStructure, course?.patches.map((item) => item.id) ?? []);
  const neighbors = lessonNeighbors(ids, selectedLessonId);
  const unfinished = pipelineUnfinished(initialPipeline, componentCount);
  const [aiOpen, setAiOpen] = useState(() => defaultAiOpen({ kc: selectedLessonId, mode, unfinished }));
  const [pane, setPane] = useState<StudioPane>(() =>
    studioPaneOf(paneQuery, defaultStudioPane({ courseId: course?.id, kc: selectedLessonId })),
  );
  const courseHref = course
    ? studioHref(surface, {
        course: course.id,
        kc: selectedLessonId,
        panel: work === "lesson" || work === "settings" ? undefined : work,
        mode: mode === "chat" ? "chat" : undefined,
        pane: mobile ? pane : undefined,
      })
    : studioHref(surface);
  const progress =
    mobile && course
      ? studioMobileProgress({
          lessonFormat: course.lesson_format,
          goalsLessons,
          pipeline: initialPipeline,
          components: course.components,
        })
      : null;
  const selectedComponent =
    course && selectedLessonId
      ? course.components.find((item) => item.id === selectedLessonId) ??
        course.patches.find((item) => item.id === selectedLessonId) ??
        course.components[0]
      : null;

  useEffect(() => {
    if (!course) return;
    const key = `kc-studio-ai:${course.id}`;
    try {
      const stored = window.sessionStorage.getItem(key);
      if (mode === "chat") {
        setAiOpen(true);
        window.sessionStorage.setItem(key, "1");
        return;
      }
      if (stored === "0" || stored === "1") setAiOpen(stored === "1");
    } catch {
      /* Private mode can block storage. The default stays. */
    }
  }, [course, mode]);

  function toggleAi() {
    setAiOpen((value) => {
      const next = !value;
      if (course) {
        try {
          window.sessionStorage.setItem(`kc-studio-ai:${course.id}`, next ? "1" : "0");
        } catch {
          /* Ignore a blocked store. */
        }
      }
      return next;
    });
  }

  function showPane(next: StudioPane) {
    setPane(next);
    const url = new URL(window.location.href);
    url.searchParams.set("pane", next);
    window.history.replaceState(null, "", `${url.pathname}${url.search}`);
    if (!course) return;
    const resume = studioResumeFromQuery({
      course: course.id,
      kc: selectedLessonId ?? undefined,
      mode: mode === "chat" ? "chat" : undefined,
      model: initialModel,
      pane: next,
    });
    if (!resume) return;
    document.cookie = resumeCookie(MOBILE_STUDIO_RESUME_KEY, serializeResume(resume));
  }

  return (
    <CreatorDebugShell
      className={`ds-shell studio-shell kc-screen kc-studio-shell${mobile ? " kc-mobile-creator" : ""}${aiOpen ? " is-ai-open" : ""}`}
      scope={promptScope}
      turn={promptTurn}
    >
      <KcBanner name={mobile ? "Mobile course creator" : "KC Course Creator"} learnerNav={false}>
        <div className="kc-fast">
          <CreatorDebugButton />
        </div>
      </KcBanner>
      {mobile ? (
        <KcMobileCreatorChrome
          kind="studio"
          surface={surface}
          courseId={course?.id ?? null}
          courseTitle={course?.title ?? null}
          mode={mode}
          courses={initialCourses}
          progress={progress}
        />
      ) : null}
      {mobile && course ? (
        <KcMobileCreatorRemember
          kind="studio"
          course={course.id}
          kc={selectedLessonId}
          mode={mode}
          model={initialModel}
          pane={pane}
        />
      ) : null}
      <div className="kc-studio-frame" data-pane={mobile ? pane : undefined}>
        <aside className="kc-studio-courses" aria-label="Courses">
          <p className="kc-studio-kicker">Courses</p>
          <KcNewCourse surface={surface} />
          <KcCourseList
            courses={initialCourses}
            activeId={course?.id ?? null}
            hrefBase={`${studioHref(surface)}?course=`}
            hrefSuffix={mobile ? "&pane=work" : ""}
            alwaysOpen
            searchable
          />
        </aside>
        {course && initialPipeline ? (
          <>
            <aside className="kc-studio-outline" aria-label="Outline">
              <KcStructureList
                courseId={course.id}
                structure={initialStructure}
                patches={course.patches}
                order={order}
                mode={mode}
                lessonFormat={course.lesson_format}
                surface={surface}
                selectedId={selectedLessonId}
                panel={work}
                courseTitle={course.title}
                status={courseStatus(course)}
              />
            </aside>
            <section className="kc-studio-work" aria-label="Work">
              <KcStudioActions
                course={course}
                surface={surface}
                panel={work}
                pane={pane}
                mode={mode}
                selectedLessonId={selectedLessonId}
                previousId={neighbors.previous}
                nextId={neighbors.next}
                aiOpen={aiOpen}
                onToggleAi={toggleAi}
              />
              <div className="kc-work-body">
                {readyGroups ? <KcReadyProblems groups={readyGroups} /> : null}
                {initialError && !readyGroups ? (
                  <div className="banner" role="alert">
                    <p>{initialError}</p>
                  </div>
                ) : null}
                {work === "settings" ? (
                  <KcCourseSettings
                    course={course}
                    drafted={Boolean(initialPipeline.brief || initialPipeline.blueprint)}
                    surface={surface}
                  />
                ) : null}
                {work === "maps" ? <KcMapsPanel course={course} savePath={`/kc/courses/${course.id}/maps`} /> : null}
                {work === "import" ? (
                  <KcCourseTransfer
                    courseId={course.id}
                    title={course.title}
                    audience={course.audience}
                    curriculum={syllabus}
                    inline
                  />
                ) : null}
                {work === "history" ? <KcCourseHistory text={course.history ?? ""} startOpen /> : null}
                {work === "lesson" && selectedComponent ? (
                  <>
                    <KcGoalsEditor key={selectedLessonId} course={course} component={selectedComponent} />
                    <KcGoalsDraft
                      course={course}
                      model={initialModel}
                      nodeId={selectedLessonId}
                      autoStart={autoDraft}
                      surface={surface}
                      scope="lesson"
                    />
                  </>
                ) : null}
              </div>
            </section>
            <aside className="kc-studio-ai" aria-label="AI" hidden={!mobile && !aiOpen}>
              <div className="kc-ai-tabs" role="tablist" aria-label="AI mode">
                <a
                  href={studioHref(surface, {
                    course: course.id,
                    kc: selectedLessonId,
                    panel: work === "lesson" || work === "settings" ? undefined : work,
                    pane: mobile ? "ai" : undefined,
                  })}
                  aria-current={mode === "chat" ? undefined : "page"}
                  role="tab"
                >
                  Wizard
                </a>
                <a
                  href={studioHref(surface, {
                    course: course.id,
                    kc: selectedLessonId,
                    panel: work === "lesson" || work === "settings" ? undefined : work,
                    mode: "chat",
                    pane: mobile ? "ai" : undefined,
                  })}
                  aria-current={mode === "chat" ? "page" : undefined}
                  role="tab"
                  onClick={() => {
                    try {
                      window.sessionStorage.setItem(`kc-studio-ai:${course.id}`, "1");
                    } catch {
                      /* Ignore a blocked store. */
                    }
                  }}
                >
                  Chat
                </a>
              </div>
              {mode === "chat" ? (
                <KcCourseChat key={course.id} courseId={course.id} model={initialModel} pipeline={initialPipeline} />
              ) : (
                <>
                  <KcPipelinePanel
                    key={course.id}
                    courseId={course.id}
                    model={initialModel}
                    pipeline={initialPipeline}
                    componentCount={componentCount}
                    pasteNote={pasteNote}
                    cutNotes={cutNotes}
                    lessonFormat="items"
                    surface={surface}
                  />
                  <KcGoalsDraft
                    course={course}
                    model={initialModel}
                    nodeId={selectedLessonId}
                    autoStart={autoDraft && work !== "lesson"}
                    surface={surface}
                    scope="all"
                  />
                </>
              )}
            </aside>
          </>
        ) : (
          <section className="kc-studio-work" aria-label="Work">
            {initialError ? (
              <div className="banner" role="alert">
                <p>{initialError}</p>
              </div>
            ) : null}
            <div className="ds-empty">
              <p>Choose a course, or create one.</p>
            </div>
          </section>
        )}
      </div>
      {mobile ? (
        <nav className="kc-studio-bar" aria-label="Studio panels">
          {(
            [
              ["courses", "Courses"],
              ["outline", "Outline"],
              ["work", "Work"],
              ["ai", "AI"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              className={pane === id ? "is-on" : undefined}
              aria-current={pane === id ? "page" : undefined}
              disabled={!course && id !== "courses"}
              onClick={() => showPane(id)}
            >
              {label}
            </button>
          ))}
        </nav>
      ) : null}
      {initialNetwork && course ? (
        <NetworkModal title={course.title} network={initialNetwork} closeHref={courseHref} />
      ) : null}
    </CreatorDebugShell>
  );
}

function NetworkModal({ title, network, closeHref }: { title: string; network: KcNetwork; closeHref: string }) {
  return (
    <div className="kc-modal" role="presentation">
      <div className="kc-modal-card" role="dialog" aria-modal="true" aria-label={`${title} network`}>
        <div className="kc-actions">
          <h2>Network</h2>
          <a href={closeHref}>Close</a>
        </div>
        <p className="ds-quiet">View only. A node is a component. Patches sit at the edge.</p>
        <NetworkMap network={network} />
        <ul className="kc-edge-list">
          {network.edges.map((edge, index) => (
            <li key={index}>
              {edge.from_code} {edge.kind === "prerequisite_of" ? "is a prerequisite of" : "encompasses"} {edge.to_code}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
