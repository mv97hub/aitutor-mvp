import {
  DEPTH_BLOCKS,
  canGoDeeper,
  depthBlocksReached,
  depthReachedLabel,
  finishDepthHint,
  finishDepthLabel,
  finishDepthMet,
  type KcItemGoal,
  type KcItemsPayload,
} from "@/lib/kc-items";

function DepthBar({ goal }: { goal: KcItemGoal }) {
  const reached = depthBlocksReached(goal.depth_shown);
  return (
    <div
      className="il-depth-bar"
      role="img"
      aria-label={`Progress to mastery: ${depthReachedLabel(goal)}`}
    >
      {DEPTH_BLOCKS.map((label, index) => (
        <span key={label} className={reached > index ? "is-filled" : undefined}>
          {label}
        </span>
      ))}
    </div>
  );
}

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
      {goals.map((goal) => {
        const deeper = Boolean(onGoDeeper && canGoDeeper(goal, finishDepth));
        const met = finishDepthMet(goal, finishDepth);
        return (
          <li key={goal.id}>
            <strong>{goal.text}</strong>
            <DepthBar goal={goal} />
            {met ? <span className="il-goal-met">Finish depth met</span> : null}
            {deeper ? (
              <div className="il-goal-actions">
                <button type="button" className="il-go-deeper il-chip-btn" onClick={() => onGoDeeper?.(goal)}>
                  Get deeper
                </button>
              </div>
            ) : null}
          </li>
        );
      })}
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
  const hint = finishDepthHint(items.goals, items.finish_depth, items.core_shown, items.core_total);
  return (
    <section className="il-panel il-goals-panel" aria-label="Key success">
      <h2>Key success</h2>
      <p className="il-goals-question">{items.big_question}</p>
      {finish ? <p className="il-finish-depth">Finish depth: {finish}</p> : null}
      {hint ? <p className="il-finish-depth">{hint}</p> : null}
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
