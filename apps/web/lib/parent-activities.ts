/** Write lesson activities two at a time. One failure does not cancel the rest. */

export type LessonResult<T> = {
  done: T[];
  failed: { job: T; error: unknown }[];
};

export async function writeLessons<T>(
  jobs: T[],
  write: (job: T) => Promise<void>,
  width = 2,
  cancelled: () => boolean = () => false,
): Promise<LessonResult<T>> {
  const done: T[] = [];
  const failed: { job: T; error: unknown }[] = [];
  let next = 0;

  async function worker() {
    for (;;) {
      if (cancelled()) return;
      const index = next;
      next += 1;
      if (index >= jobs.length) return;
      const job = jobs[index];
      try {
        await write(job);
        done.push(job);
      } catch (error) {
        failed.push({ job, error });
      }
    }
  }

  const workers = Math.max(1, Math.min(width, jobs.length));
  await Promise.all(Array.from({ length: workers }, () => worker()));
  return { done, failed };
}

/** The next set-up model, or null when this is the only one. */
export function anotherModel(current: string, available: string[]): string | null {
  const rest = available.filter((id) => id && id !== current);
  return rest[0] ?? null;
}
