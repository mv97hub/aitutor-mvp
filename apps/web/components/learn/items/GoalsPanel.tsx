import {
  canGoDeeper,
  depthReachedLabel,
  finishDepthLabel,
  finishDepthMet,
  type KcItemGoal,
  type KcItemsPayload,
} from "@/lib/kc-items";

function GoalRows({
  goals,
  finishDepth,
  onGoDeeper,
}: {
  goals: KcItemGoal[];
  finishDepth?: string;
  onGoDeeper?: (goal: KcItemGoal) => void;
}) {
  return (
    <ul>
      {goals.map((goal) => (
        <li key={goal.id}>
          <strong>{goal.text}</strong>
          <span>{depthReachedLabel(goal)}</span>
          {finishDepthMet(goal, finishDepth) ? <span>Finish depth met</span> : null}
          {onGoDeeper && canGoDeeper(goal, finishDepth) ? (
            <button type="button" className="il-go-deeper" onClick={() => onGoDeeper(goal)}>
              Go deeper
            </button>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

export function GoalsPanel({
  items,
  onGoDeeper,
}: {
  items: KcItemsPayload;
  onGoDeeper?: (goal: KcItemGoal) => void;
}) {
  const core = items.goals.filter((goal) => goal.priority !== "stretch");
  const extras = items.goals.filter((goal) => goal.priority === "stretch");
  const finish = finishDepthLabel(items.finish_depth);
  return (
    <section className="il-panel" aria-label="Key success">
      <h2>Key success</h2>
      <p>{items.big_question}</p>
      {finish ? <p className="il-finish-depth">Finish depth: {finish}</p> : null}
      <GoalRows goals={core} finishDepth={items.finish_depth} onGoDeeper={onGoDeeper} />
      {extras.length ? (
        <>
          <h3>Optional extras</h3>
          <GoalRows goals={extras} finishDepth={items.finish_depth} onGoDeeper={onGoDeeper} />
        </>
      ) : null}
    </section>
  );
}
