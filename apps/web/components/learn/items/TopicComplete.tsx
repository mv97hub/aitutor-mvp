import { depthReachedLabel, depthSubtitle, finishDepthLabel, howOutcomeWasMet, type KcItemsPayload } from "@/lib/kc-items";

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
  const finish = finishDepthLabel(items.finish_depth);
  const finishSub = depthSubtitle(items.finish_depth);
  return (
    <section className="il-complete" aria-label="Topic complete">
      <h2>{helped ? "You met every outcome, some with a hint" : "You met every outcome"}</h2>
      {finish ? (
        <p className="il-finish-depth">
          Finish depth: {finish}
          {finishSub ? ` (${finishSub})` : ""}
        </p>
      ) : null}
      <ul>
        {finished.goals.map((goal) => {
          const sub = depthSubtitle(goal.depth_shown);
          return (
            <li key={goal.id}>
              <strong>{goal.text}</strong>
              <span>
                {depthReachedLabel(goal)}
                {sub ? ` (${sub})` : ""} · {howOutcomeWasMet(goal.status)}
              </span>
              {goal.child_view ? <span>You said you were {goal.child_view.replace("_", " ")}</span> : null}
            </li>
          );
        })}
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
