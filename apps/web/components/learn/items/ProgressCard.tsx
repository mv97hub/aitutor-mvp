import { ringFraction, type KcItemsPayload } from "@/lib/kc-items";

export function ProgressCard({ items }: { items: KcItemsPayload }) {
  const fraction = ringFraction(items.core_shown, items.core_total);
  return (
    <section className="il-panel" aria-label="How this chat is going">
      <h2>How this chat is going</h2>
      <p>
        {items.core_shown} of {items.core_total} outcomes
      </p>
      <div className="il-ring" style={{ ["--il-ring" as string]: String(fraction) }} />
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
