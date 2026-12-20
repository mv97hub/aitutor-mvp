import { KcStudio } from "@/components/KcStudio";
import { api } from "@/lib/api";
import type { KcCourse, KcNetwork, KcPipeline, KcStructure } from "@/lib/kc";
import { kcModel } from "@/lib/kc-models";
import type { PromptTurn } from "@/lib/kc-prompt-log";

export const dynamic = "force-dynamic";

export const metadata = { title: "KC Course Creator · AI Tutor" };

export default async function KcStudioPage({
  searchParams,
}: {
  searchParams: Promise<{ course?: string; kc?: string; network?: string; model?: string; error?: string; mode?: string }>;
}) {
  const params = await searchParams;
  const model = kcModel(params.model);
  let courses: KcCourse[] = [];
  let selected: KcCourse | null = null;
  let structure: KcStructure | null = null;
  let network: KcNetwork | null = null;
  let pipeline: KcPipeline | null = null;
  let promptTurn: PromptTurn | null = null;
  let error: string | null = params.error ? decodeURIComponent(params.error) : null;
  try {
    courses = await api<KcCourse[]>("/kc/courses");
    if (params.course) {
      selected = courses.find((item) => item.id === params.course) ?? (await api<KcCourse>(`/kc/courses/${params.course}`));
      structure = await api<KcStructure>(`/kc/courses/${params.course}/structure`);
      pipeline = await api<KcPipeline>(`/kc/courses/${params.course}/pipeline`);
      if (params.network === "1") {
        network = await api<KcNetwork>(`/kc/courses/${params.course}/network`);
      }
    }
  } catch (err) {
    error = err instanceof Error ? err.message : "The studio service is not reachable.";
  }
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
    />
  );
}
