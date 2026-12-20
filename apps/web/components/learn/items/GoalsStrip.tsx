import { goalStateLabel, type KcItemsPayload } from "@/lib/kc-items";

export function GoalsStrip({ items }: { items: KcItemsPayload }) {
  return (
    <div className="il-strip" aria-label="Learning goals">
      {items.goals.map((goal) => (
        <span key={goal.id} className="il-chip">
          {goal.text}: {goalStateLabel(goal.status)}
        </span>
      ))}
    </div>
  );
}
