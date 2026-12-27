export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const { sweepParentBuilds } = await import("./lib/parent-server-build");
  await sweepParentBuilds();
  const { resumeRunningHarnessRuns } = await import("./lib/harness-start");
  await resumeRunningHarnessRuns();
}
