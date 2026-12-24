import { finishDepthHint, progressRingFraction, type KcItemsPayload } from "@/lib/kc-items";

export function ProgressCard({ items, embedded = false }: { items: KcItemsPayload; embedded?: boolean }) {
  const shown = items.goals.filter((goal) => goal.priority !== "stretch" && (goal.status === "shown" || goal.status === "shown_with_help")).length;
  const total = items.core_total || items.goals.filter((goal) => goal.priority !== "stretch").length;
  const coreShown = Math.max(items.core_shown || 0, shown);
  const fraction = progressRingFraction(items);
  const hint = finishDepthHint(items.goals, items.finish_depth, coreShown, total);
  const showDepthSteps = (items.evidence_total ?? 0) > total && (items.evidence_done ?? 0) > 0 && coreShown < total;
  return (
    <section className="il-panel" aria-label="How this chat is going">
      {embedded ? null : <h2>How this chat is going</h2>}
      <p>
        {coreShown} of {total} outcomes
      </p>
      {showDepthSteps ? (
        <p className="il-depth-steps">
          {items.evidence_done} of {items.evidence_total} depth steps shown
        </p>
      ) : null}
      {hint ? <p className="il-finish-depth">{hint}</p> : null}
      <div
        className="il-ring"
        role="progressbar"
        aria-label="Outcome progress"
        aria-valuemin={0}
        aria-valuemax={items.evidence_total > 0 ? items.evidence_total : total}
        aria-valuenow={items.evidence_total > 0 ? items.evidence_done : coreShown}
        style={{ ["--il-ring" as string]: String(fraction) }}
      />
      <ul>
        {items.signals.map((signal) => (
          <li key={signal.key}>
            {signal.label}: {signal.value}
          </li>
        ))}
      </ul>
      {items.strength_line ? <p>{items.strength_line}</p> : null}
    </section>
  );
}
