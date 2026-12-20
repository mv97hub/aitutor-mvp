import { depthReachedLabel, finishDepthLabel, type KcItemsPayload } from "@/lib/kc-items";

export function GoalsPanel({ items }: { items: KcItemsPayload }) {
  const core = items.goals.filter((goal) => goal.priority !== "stretch");
  const extras = items.goals.filter((goal) => goal.priority === "stretch");
  const finish = finishDepthLabel(items.finish_depth);
  return (
    <section className="il-panel" aria-label="Key success">
      <h2>Key success</h2>
      <p>{items.big_question}</p>
      {finish ? <p className="il-finish-depth">Finish depth: {finish}</p> : null}
      <ul>
        {core.map((goal) => (
          <li key={goal.id}>
            <strong>{goal.text}</strong>
            <span>{depthReachedLabel(goal)}</span>
          </li>
        ))}
      </ul>
      {extras.length ? (
        <>
          <h3>Optional extras</h3>
          <ul>
            {extras.map((goal) => (
              <li key={goal.id}>
                <strong>{goal.text}</strong>
                <span>{depthReachedLabel(goal)}</span>
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </section>
  );
}
