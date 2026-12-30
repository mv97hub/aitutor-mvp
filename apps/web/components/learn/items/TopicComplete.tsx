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
  const kept = finished.kept ?? [];
  const wonders = items.wonders ?? [];
  const keptBits = [
    kept.some((item) => item.kind === "want") ? "wants" : "",
    kept.some((item) => item.kind === "stuck") ? "stuck areas" : "",
    kept.some((item) => item.kind === "interest") ? "interests" : "",
    kept.some((item) => item.kind === "what_works") ? "what worked" : "",
    kept.some((item) => item.kind === "self_view") ? "self views" : "",
    wonders.length ? "saved questions" : "",
  ].filter(Boolean);
  const keptSentence =
    keptBits.length === 0
      ? "Your tutor keeps the outcomes you showed and the questions you saved."
      : keptBits.length === 1
        ? `Your tutor keeps the ${keptBits[0]} from this lesson.`
        : `Your tutor keeps the ${keptBits.slice(0, -1).join(", ")}, and ${keptBits[keptBits.length - 1]} from this lesson.`;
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
      {wonders.length ? (
        <>
          <h3>Saved questions</h3>
          <ul>
            {wonders.map((wonder) => (
              <li key={wonder.id}>{wonder.text}</li>
            ))}
          </ul>
        </>
      ) : null}
      {kept.length ? (
        <>
          <h3>What the tutor will remember</h3>
          <ul>
            {kept.map((item, index) => (
              <li key={`${item.kind}-${index}`}>
                {item.label || item.kind}: {item.text}
              </li>
            ))}
          </ul>
          <p>{keptSentence}</p>
        </>
      ) : (
        <>
          <h3>What the tutor will remember</h3>
          <p>{keptSentence}</p>
        </>
      )}
      {finished.course_summary ? <p>{finished.course_summary}</p> : null}
      <a href={courseHref}>Back to the course</a>
    </section>
  );
}
