import { depthReachedLabel, type KcItemsPayload } from "@/lib/kc-items";

export function GoalsStrip({ items }: { items: KcItemsPayload }) {
  return (
    <div className="il-strip" aria-label="Topic Goals">
      {items.goals.map((goal) => (
        <span key={goal.id} className="il-chip">
          {goal.text}: {depthReachedLabel(goal)}
        </span>
      ))}
    </div>
  );
}
