import { redirect } from "next/navigation";

export const dynamic = "force-dynamic";

export const metadata = { title: "Mobile course creator · AI Tutor" };

export default async function KcCreatorMobilePage({
  searchParams,
}: {
  searchParams: Promise<{ course?: string; kc?: string; model?: string }>;
}) {
  const params = await searchParams;
  const query = new URLSearchParams();
  if (params.course) query.set("course", params.course);
  if (params.kc) query.set("kc", params.kc);
  if (params.model) query.set("model", params.model);
  const suffix = query.toString();
  redirect(suffix ? `/kc-studio-mobile?${suffix}` : "/kc-studio-mobile");
}
