import { goalStateLabel, type KcItemsPayload } from "@/lib/kc-items";

export function GoalsPanel({ items }: { items: KcItemsPayload }) {
  const core = items.goals.filter((goal) => goal.priority !== "stretch");
  const extras = items.goals.filter((goal) => goal.priority === "stretch");
  return (
    <section className="il-panel" aria-label="Learning goals">
      <h2>Learning goals</h2>
      <p>{items.big_question}</p>
      <ul>
        {core.map((goal) => (
          <li key={goal.id}>
            <strong>{goal.text}</strong>
            <span> {goalStateLabel(goal.status)}</span>
            <span className="il-chips">
              {goal.evidence.map((piece) => (
                <i key={piece.kind} className={piece.state === "open" ? "il-chip" : "il-chip il-chip-on"}>
                  {piece.kind === "own_words" ? "Own words" : piece.kind === "new_case" ? "New case" : "Check"}
                </i>
              ))}
            </span>
          </li>
        ))}
      </ul>
      {extras.length ? (
        <>
          <h3>Extras</h3>
          <ul>
            {extras.map((goal) => (
              <li key={goal.id}>
                <strong>{goal.text}</strong>
                <span>{goalStateLabel(goal.status)}</span>
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </section>
  );
}
