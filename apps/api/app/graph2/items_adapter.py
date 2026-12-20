"""Turn a finished goals lesson into the blocks Graph-2 already reads.

This module may import only app.graph2 and app.block_catalog.
"""

from __future__ import annotations

from app.block_catalog import SKILL_KEYS


def judge_spec(node: object) -> dict:
    """A mastery spec Graph-2 can score. Goals lessons store claims without the block fields."""
    raw = getattr(node, "mastery_spec", None)
    spec = dict(raw) if isinstance(raw, dict) else {}
    claims = [item for item in (spec.get("claims") or []) if isinstance(item, dict) and item.get("statement")]
    skills: list[str] = []
    for claim in claims:
        for skill in claim.get("skills") or []:
            if skill in SKILL_KEYS and skill not in skills:
                skills.append(skill)
    level = spec.get("target_level")
    if level not in (0, 1, 2, 3):
        level = 2
    archetype = spec.get("archetype") if spec.get("archetype") else "causal_systems"
    return {
        "archetype": archetype,
        "claims": claims,
        "target_level": level,
        "skills": skills or list(spec.get("skills") or []),
    }


def adapt_goals_session(
    *,
    evidence: list[dict],
    messages: list[dict],
) -> dict:
    """One block per counted piece of evidence. A check is mcq. Own words are teach_back."""
    blocks: list[dict] = []
    results: list[dict] = []
    by_seq = {int(message.get("seq") or 0): message for message in messages if isinstance(message, dict)}
    for index, row in enumerate(evidence):
        if not isinstance(row, dict) or row.get("status") != "counted":
            continue
        kind = str(row.get("kind") or "")
        block_type = "mcq" if kind == "check" else "teach_back"
        block_id = f"ev_{index + 1}"
        goal_id = str(row.get("item_id") or "")
        quote = str(row.get("quote") or "")
        child = by_seq.get(int(row.get("message_seq") or 0)) or {}
        child_line = quote or str(child.get("content") or "")
        helped = bool(row.get("with_help"))
        blocks.append(
            {
                "id": block_id,
                "type": block_type,
                "claim_ids": [goal_id] if goal_id else [],
                "data": {"question_stem": child_line, "target_skill": "evidence"},
            }
        )
        results.append(
            {
                "id": block_id,
                "block_id": block_id,
                "outcome": "fragile" if helped else "passed",
                "verdict": "fragile" if helped else "known",
                "attempts": 1,
                "revealed": helped,
                "substep_log": [
                    {
                        "substep": "choice" if block_type == "mcq" else "initial_explanation",
                        "child_lines": [child_line] if child_line else [],
                        "tutor_lines": [],
                        "passed": not helped,
                        "revealed": helped,
                        "attempts": 1,
                    }
                ],
            }
        )
    adapted_messages = []
    for message in messages:
        if isinstance(message, dict):
            adapted_messages.append(
                {
                    "role": message.get("role"),
                    "content": message.get("content"),
                    "seq": message.get("seq"),
                    "step": message.get("step") or 0,
                }
            )
    return {"blocks": blocks, "block_results": results, "messages": adapted_messages}
