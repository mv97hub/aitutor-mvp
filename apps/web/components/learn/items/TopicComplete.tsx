import { goalStateLabel, type KcItemsPayload } from "@/lib/kc-items";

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
      <h2>{helped ? "You got every goal, some with a hint" : "You got every goal"}</h2>
      <ul>
        {finished.goals.map((goal) => (
          <li key={goal.id}>
            {goal.text}: {goalStateLabel(goal.status)}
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
      <a href={courseHref}>Back to the course</a>
    </section>
  );
}
