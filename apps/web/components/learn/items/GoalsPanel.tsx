import {
  DEPTH_BLOCKS,
  canGoDeeper,
  depthBlocksReached,
  depthReachedLabel,
  finishDepthHint,
  finishDepthLabel,
  finishDepthMet,
  moveOnTarget,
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
  allGoals,
  finishDepth,
  onGoDeeper,
  onMoveOn,
}: {
  goals: KcItemGoal[];
  allGoals: KcItemGoal[];
  finishDepth?: string;
  onGoDeeper?: (goal: KcItemGoal) => void;
  onMoveOn?: (goal: KcItemGoal) => void;
}) {
  return (
    <ul>
      {goals.map((goal) => {
        const next = moveOnTarget(allGoals, finishDepth, goal.id) as KcItemGoal | null;
        return (
          <li key={goal.id}>
            <strong>{goal.text}</strong>
            <DepthBar goal={goal} />
            <span className="il-goal-depth">{depthReachedLabel(goal)}</span>
            {finishDepthMet(goal, finishDepth) ? <span className="il-goal-met">Finish depth met</span> : null}
            <div className="il-goal-actions">
              {onMoveOn && next ? (
                <button type="button" className="il-move-on il-chip-btn" onClick={() => onMoveOn(next)}>
                  Move on
                </button>
              ) : null}
              {onGoDeeper && canGoDeeper(goal, finishDepth) ? (
                <button type="button" className="il-go-deeper il-chip-btn" onClick={() => onGoDeeper(goal)}>
                  Get deeper
                </button>
              ) : null}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export function GoalsPanel({
  items,
  onGoDeeper,
  onMoveOn,
}: {
  items: KcItemsPayload;
  onGoDeeper?: (goal: KcItemGoal) => void;
  onMoveOn?: (goal: KcItemGoal) => void;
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
      <GoalRows
        goals={core}
        allGoals={items.goals}
        finishDepth={items.finish_depth}
        onGoDeeper={onGoDeeper}
        onMoveOn={onMoveOn}
      />
      {extras.length ? (
        <>
          <h3>Optional extras</h3>
          <GoalRows
            goals={extras}
            allGoals={items.goals}
            finishDepth={items.finish_depth}
            onGoDeeper={onGoDeeper}
            onMoveOn={onMoveOn}
          />
        </>
      ) : null}
    </section>
  );
}
