import { finishDepthHint, ringFraction, type KcItemsPayload } from "@/lib/kc-items";

export function ProgressCard({ items, embedded = false }: { items: KcItemsPayload; embedded?: boolean }) {
  const shown = items.goals.filter((goal) => goal.priority !== "stretch" && (goal.status === "shown" || goal.status === "shown_with_help")).length;
  const total = items.core_total || items.goals.filter((goal) => goal.priority !== "stretch").length;
  const coreShown = Math.max(items.core_shown || 0, shown);
  const fraction = ringFraction(coreShown, total);
  const hint = finishDepthHint(items.goals, items.finish_depth, coreShown, total);
  return (
    <section className="il-panel" aria-label="How this chat is going">
      {embedded ? null : <h2>How this chat is going</h2>}
      <p>
        {coreShown} of {total} outcomes
      </p>
      {hint ? <p className="il-finish-depth">{hint}</p> : null}
      <div
        className="il-ring"
        role="progressbar"
        aria-label="Outcome progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={coreShown}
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
