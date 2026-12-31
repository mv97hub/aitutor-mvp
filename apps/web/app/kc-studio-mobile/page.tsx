import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { KcStudio } from "@/components/KcStudio";
import { api } from "@/lib/api";
import type { KcCourse, KcNetwork, KcPipeline, KcStructure } from "@/lib/kc";
import type { GoalsDraftLesson } from "@/lib/kc-goals-draft";
import { MOBILE_STUDIO_RESUME_KEY, parseStudioResume, resumeStudioHref } from "@/lib/kc-creator-resume";
import { kcModel } from "@/lib/kc-models";
import type { PromptTurn } from "@/lib/kc-prompt-log";
import { groupsFromReadiness, type GroupedReadyProblems } from "@/lib/kc-ready-problems";

export const dynamic = "force-dynamic";

export const metadata = { title: "Mobile course creator · AI Tutor" };

export default async function KcStudioMobilePage({
  searchParams,
}: {
  searchParams: Promise<{
    course?: string;
    kc?: string;
    network?: string;
    model?: string;
    error?: string;
    mode?: string;
    ready?: string;
    draft?: string;
    panel?: string;
    pane?: string;
  }>;
}) {
  const params = await searchParams;
  const model = kcModel(params.model);
  let courses: KcCourse[] = [];
  let selected: KcCourse | null = null;
  let structure: KcStructure | null = null;
  let network: KcNetwork | null = null;
  let pipeline: KcPipeline | null = null;
  const promptTurn: PromptTurn | null = null;
  let error: string | null = params.error ? decodeURIComponent(params.error) : null;
  let readyGroups: GroupedReadyProblems | null = null;
  let goalsLessons: GoalsDraftLesson[] | null = null;
  let resumeHref: string | null = null;
  try {
    courses = await api<KcCourse[]>("/kc/courses");
    if (!params.course) {
      const resume = parseStudioResume((await cookies()).get(MOBILE_STUDIO_RESUME_KEY)?.value);
      resumeHref = resumeStudioHref(
        resume,
        courses.map((item) => item.id),
      );
    }
    if (params.course) {
      selected = courses.find((item) => item.id === params.course) ?? (await api<KcCourse>(`/kc/courses/${params.course}`));
      structure = await api<KcStructure>(`/kc/courses/${params.course}/structure`);
      pipeline = await api<KcPipeline>(`/kc/courses/${params.course}/pipeline`);
      if (params.network === "1") {
        network = await api<KcNetwork>(`/kc/courses/${params.course}/network`);
      }
      if (params.ready === "0") {
        const readiness = await api<{
          lessons?: { id?: string; title?: string; problems?: string[] }[];
          course?: string[];
        }>(`/kc/courses/${params.course}/readiness`);
        readyGroups = groupsFromReadiness(params.course, readiness, "mobile");
      }
      if (selected) {
        const draft = await api<{ lessons?: GoalsDraftLesson[] }>(`/kc/courses/${params.course}/goals-draft`);
        goalsLessons = draft.lessons ?? [];
      }
    }
  } catch (err) {
    error = err instanceof Error ? err.message : "The studio service is not reachable.";
  }
  if (resumeHref) redirect(resumeHref);
  return (
    <KcStudio
      initialCourses={courses}
      initialCourse={selected}
      initialStructure={structure}
      initialNetwork={network}
      initialPipeline={pipeline}
      initialModel={model}
      initialError={error}
      promptScope={selected ? `course:${selected.id}` : ""}
      promptTurn={promptTurn}
      mode={params.mode === "chat" ? "chat" : "wizard"}
      selectedLessonId={params.kc ?? null}
      autoDraft={params.draft === "1"}
      readyGroups={readyGroups}
      goalsLessons={goalsLessons}
      surface="mobile"
      panel={params.panel ?? null}
      pane={params.pane ?? null}
    />
  );
}
