import Link from "next/link";

import { CreatorDebugButton, CreatorDebugShell } from "@/components/CreatorDebug";
import { KcBanner } from "@/components/KcBanner";
import { KcBlockScope } from "@/components/KcBlockCanvas";
import { KcCourseHistory } from "@/components/KcCourseHistory";
import { KcCourseList } from "@/components/KcCourseList";
import { KcCourseSettings } from "@/components/KcIntakeForm";
import { NetworkMap } from "@/components/KcNetwork";
import { KcNewCourse } from "@/components/KcNewCourse";
import { KcCourseChat } from "@/components/KcCourseChat";
import { KcCourseTransfer } from "@/components/KcCourseTransfer";
import { KcMobileCreatorChrome } from "@/components/KcMobileCreatorChrome";
import { KcMobileCreatorRemember } from "@/components/KcMobileCreatorRemember";
import { KcMobileFold } from "@/components/KcMobileFold";
import { KcPipelinePanel } from "@/components/KcPipeline";
import { KcGoalsDraft } from "@/components/KcGoalsDraft";
import { KcGoalsEditor } from "@/components/KcGoalsEditor";
import { KcReadyProblems } from "@/components/KcReadyProblems";
import type { GroupedReadyProblems } from "@/lib/kc-ready-problems";
import { KcStructureList } from "@/components/KcStructureList";
import { PASTE_OVERRIDE_NOTE, intakeCutNotes, pasteOverridesDepth, pastedCurriculumCount } from "@/lib/kc-curriculum";
import { studioHref, type CreatorSurface } from "@/lib/kc-creator-surface";
import type { GoalsDraftLesson } from "@/lib/kc-goals-draft";
import { studioMobileProgress } from "@/lib/kc-mobile-progress";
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
  const courseHref = course ? studioHref(surface, { course: course.id }) : studioHref(surface);
  const progress =
    mobile && course
      ? studioMobileProgress({
          lessonFormat: course.lesson_format,
          goalsLessons,
          pipeline: initialPipeline,
          components: course.components,
        })
      : null;

  return (
    <CreatorDebugShell
      className={`ds-shell studio-shell kc-screen${mobile ? " kc-mobile-creator" : ""}`}
      scope={promptScope}
      turn={promptTurn}
    >
      <KcBanner name={mobile ? "Mobile course creator" : "KC Course Creator"} learnerNav={false}>
        <div className="kc-fast">
          {course ? (
            <KcBlockScope
              courseId={course.id}
              nodeId=""
              model={initialModel}
              allowed={course.allowed_block_types}
              surface="studio"
              mobile={mobile}
            />
          ) : null}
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
        />
      ) : null}
      <aside className="ds-side">
        <Link href="/manage-kc-courses" className="studio-manage-link">
          Manage KC courses
        </Link>
        <KcNewCourse surface={surface} />
        <KcCourseList
          courses={initialCourses}
          activeId={course?.id ?? null}
          hrefBase={`${studioHref(surface)}?course=`}
        />
      </aside>
      <section className="studio-stage kc-course-stage">
        {readyGroups ? <KcReadyProblems groups={readyGroups} /> : null}
        {initialError && !readyGroups ? (
          <div className="banner" role="alert">
            <p>{initialError}</p>
          </div>
        ) : null}
        {!course ? (
          <div className="ds-empty">
            <p>Choose a course, or create one.</p>
          </div>
        ) : null}
        {course && initialPipeline ? (
          <>
            <KcMobileFold mobile={mobile} title="Course settings">
              <KcCourseSettings
                course={course}
                drafted={Boolean(initialPipeline.brief || initialPipeline.blueprint)}
                surface={surface}
              />
            </KcMobileFold>
            <div className="kc-modes" aria-label="Course creator">
              <a href={studioHref(surface, { course: course.id })} aria-current={mode === "chat" ? undefined : "page"}>
                Wizard
              </a>
              <a
                href={studioHref(surface, { course: course.id, mode: "chat" })}
                aria-current={mode === "chat" ? "page" : undefined}
              >
                Chat
              </a>
              <KcCourseTransfer courseId={course.id} title={course.title} audience={course.audience} curriculum={syllabus} />
            </div>
            {course.lesson_format === "items" ? (
              <KcMobileFold mobile={mobile} title="Lesson goals draft" defaultOpen>
                <KcGoalsDraft
                  course={course}
                  model={initialModel}
                  nodeId={selectedLessonId}
                  autoStart={autoDraft}
                  surface={surface}
                />
              </KcMobileFold>
            ) : null}
            {course.lesson_format === "items" && selectedLessonId ? (
              <KcMobileFold mobile={mobile} title="Lesson goals" defaultOpen>
                <KcGoalsEditor
                  key={selectedLessonId}
                  course={course}
                  component={
                    course.components.find((item) => item.id === selectedLessonId) ??
                    course.patches.find((item) => item.id === selectedLessonId) ??
                    course.components[0]
                  }
                />
              </KcMobileFold>
            ) : null}
            <div className="studio-columns">
              <div className="studio-tree" aria-label="Course structure">
                <KcMobileFold mobile={mobile} title="Course structure" defaultOpen>
                  <KcStructureList
                    courseId={course.id}
                    structure={initialStructure}
                    patches={course.patches}
                    order={order}
                    mode={mode}
                    lessonFormat={course.lesson_format}
                    surface={surface}
                  />
                </KcMobileFold>
              </div>
              <div className="studio-chat">
                <div className="ds-scroll">
                  <div className="ds-column">
                    <KcMobileFold mobile={mobile} title={mode === "chat" ? "Course chat" : "Wizard"} defaultOpen>
                      {mode === "chat" ? (
                        <KcCourseChat key={course.id} courseId={course.id} model={initialModel} pipeline={initialPipeline} />
                      ) : (
                        <KcPipelinePanel
                          key={course.id}
                          courseId={course.id}
                          model={initialModel}
                          pipeline={initialPipeline}
                          componentCount={componentCount}
                          pasteNote={pasteNote}
                          cutNotes={cutNotes}
                          lessonFormat={course.lesson_format === "blocks" ? "blocks" : "items"}
                          surface={surface}
                        />
                      )}
                    </KcMobileFold>
                  </div>
                </div>
              </div>
            </div>
            <KcMobileFold mobile={mobile} title="Course history">
              <KcCourseHistory text={course.history ?? ""} />
            </KcMobileFold>
          </>
        ) : null}
      </section>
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
