import { progressLabel, progressPercent, type MobileCreatorProgress } from "@/lib/kc-mobile-progress";

/** Completed and pending counts that stay under the mobile creator chrome. */
export function KcMobileProgress({ progress }: { progress: MobileCreatorProgress }) {
  const percent = progressPercent(progress);
  const noun = progress.noun === "lesson" ? "lessons" : progress.noun === "unit" ? "units" : "components";
  return (
    <div className="kc-mobile-progress" aria-label={`${noun} progress`}>
      <p className="kc-mobile-progress-label">{progressLabel(progress)}</p>
      <span
        className="kc-mobile-progress-bar"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={progress.total}
        aria-valuenow={progress.completed}
        aria-label={`${progress.completed} of ${progress.total} ${noun} completed, ${progress.pending} pending`}
      >
        <i style={{ width: `${percent}%` }} />
      </span>
    </div>
  );
}
