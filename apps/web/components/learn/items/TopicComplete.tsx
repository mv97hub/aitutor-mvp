import { goalStateLabel, howOutcomeWasMet, type KcItemsPayload } from "@/lib/kc-items";

export function TopicComplete({
  items,
  courseHref,
}: {
  items: KcItemsPayload;
  courseHref: string;
}) {
  const finished = items.finished;
  if (!finished) return null;
  const helped = finished.goals.some((goal) => goal.status === "shown_with_help");
  return (
    <section className="il-complete" aria-label="Topic complete">
      <h2>{helped ? "You met every outcome, some with a hint" : "You met every outcome"}</h2>
      <ul>
        {finished.goals.map((goal) => (
          <li key={goal.id}>
            <strong>{goal.text}</strong>
            <span>
              {goalStateLabel(goal.status)} · {howOutcomeWasMet(goal.status)}
            </span>
            {goal.child_view ? <span>You said you were {goal.child_view.replace("_", " ")}</span> : null}
          </li>
        ))}
      </ul>
      {(items.wonders ?? []).length ? (
        <>
          <h3>Saved questions</h3>
          <ul>
            {(items.wonders ?? []).map((wonder) => (
              <li key={wonder.id}>{wonder.text}</li>
            ))}
          </ul>
        </>
      ) : null}
      <h3>What the tutor will remember</h3>
      <p>Your tutor keeps the outcomes you showed and the questions you saved.</p>
      <a href={courseHref}>Back to the course</a>
    </section>
  );
}
