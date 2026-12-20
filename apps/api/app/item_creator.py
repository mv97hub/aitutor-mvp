"""Draft the learning goals for one lesson of a goals-format course.

The web app makes the model call. This module only builds the prompt bundle
and checks the reply.
"""

from __future__ import annotations

from app.block_catalog import SKILL_KEYS
from app.item_spec import spec_problems, store_spec

HAND_EDITED_KEY = "goals_hand_edited"
DRAFTED_KEY = "goals_drafted"

GOALS_RULES = "\n".join(
    [
        "You write the learning goals for one lesson of a children's course. You do not write activities, scripts or a list of steps.",
        "Write three to five must-have goals and at most two extras. One idea per goal.",
        "Each goal starts with a verb that can be observed: identify, name, explain, compare, predict, solve, choose, justify. Never \"understand\", \"know\", \"learn\" or \"appreciate\".",
        "child_text says the same goal in words a child of this course's age band would use.",
        "Choose the target level: 1 when recalling it is enough, 2 when the child should explain it, 3 when the child should use it on a new case. At least one goal is level 2 or 3.",
        "The success line states what a correct answer contains. Each success check is one statement that can be tested alone against a child's answer.",
        "Misconceptions are real, common errors for this topic. Leave the list empty rather than invent one.",
        "Every goal lists the course outcomes it serves, by id.",
        "The fixed check is a multiple-choice question on one must-have goal, with three or four options and exactly one right, that can be answered without having seen the lesson chat.",
        "The big question is one the lesson answers. A hook is a short question or fact that makes a child curious.",
        "Use only facts you are sure of. Do not invent sources or quotations.",
    ]
)

_GOAL_KINDS = ("fact", "concept", "procedure", "cause", "judgement")


def _object(properties: dict) -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": list(properties),
    }


def goals_schema(outcome_ids: list[str], rule: dict) -> dict:
    """The learning_spec shape without material. Strict JSON schema, no maxItems."""
    del rule
    ids = [str(item) for item in outcome_ids if str(item).strip()] or ["o1"]
    misconception = _object({"id": {"type": "string"}, "text": {"type": "string"}})
    success = _object(
        {
            "line": {"type": "string"},
            "checks": {"type": "array", "items": {"type": "string"}},
        }
    )
    goal = _object(
        {
            "id": {"type": "string"},
            "statement": {"type": "string"},
            "child_text": {"type": "string"},
            "kind": {"type": "string", "enum": list(_GOAL_KINDS)},
            "target_level": {"type": "integer", "enum": [1, 2, 3]},
            "priority": {"type": "string", "enum": ["core", "stretch"]},
            "success": success,
            "skills": {"type": "array", "items": {"type": "string", "enum": list(SKILL_KEYS)}},
            "misconceptions": {"type": "array", "items": misconception},
            "outcome_ids": {"type": "array", "items": {"type": "string", "enum": ids}},
        }
    )
    return _object(
        {
            "version": {"type": "integer", "enum": [1]},
            "big_question": {"type": "string"},
            "hooks": {"type": "array", "items": {"type": "string"}},
            "items": {"type": "array", "items": goal},
            "fixed_check": _object(
                {
                    "question": {"type": "string"},
                    "options": {"type": "array", "items": {"type": "string"}},
                    "answer_index": {"type": "integer"},
                    "item_id": {"type": "string"},
                }
            ),
        }
    )


def goals_bundle(
    *,
    course: dict,
    node: dict,
    outcomes: list[dict],
    rule: dict,
    position: str,
    model: str,
) -> dict:
    outcome_ids = [str(item.get("id") or "") for item in outcomes if isinstance(item, dict)]
    lines = [
        GOALS_RULES,
        f"Course: {course.get('title') or ''}",
        f"Age band: {course.get('audience') or ''}",
        "Course brief:",
        str(course.get("brief") or ""),
        f"Lesson: {node.get('title') or ''}",
        f"Lesson description: {node.get('description') or ''}",
        "Prerequisites: " + (", ".join(node.get("prerequisites") or []) or "none"),
        f"Position: {position or 'not placed yet'}",
        "Course outcomes:",
    ]
    for item in outcomes:
        if isinstance(item, dict):
            lines.append(f"- {item.get('id')}: {item.get('text')}")
    claims = node.get("claims") if isinstance(node.get("claims"), list) else []
    if claims:
        lines.append("Assigned claims, as a starting point:")
        for claim in claims:
            if isinstance(claim, dict):
                lines.append(f"- {claim.get('id')}: {claim.get('statement')}")
    core_min = rule.get("core_min", 3)
    core_max = rule.get("core_max", 5)
    stretch_max = rule.get("stretch_max", 2)
    lines.append(
        f"Return {core_min} to {core_max} must-have goals and at most {stretch_max} extras."
    )
    return {
        "model": model,
        "system_prompt": "\n".join(lines),
        "user_prompt": "Write the learning goals for this lesson.",
        "schema": goals_schema(outcome_ids, rule),
    }


def clean_goals_result(result: object, outcomes: list[dict], rule: dict) -> dict:
    spec = store_spec(result)
    problems = spec_problems(spec, outcomes, rule)
    if problems:
        raise ValueError(" ".join(problems[:3]))
    return spec


def _id_list(drafting: object, key: str) -> list[str]:
    raw = drafting.get(key) if isinstance(drafting, dict) else None
    if not isinstance(raw, list):
        return []
    return [str(item) for item in raw if str(item).strip()]


def mark_goals_hand_edited(goal: object, node_id: str) -> None:
    """A creator saved this lesson in the goals editor."""
    drafting = dict(getattr(goal, "drafting", None) or {})
    edited = _id_list(drafting, HAND_EDITED_KEY)
    drafted = [item for item in _id_list(drafting, DRAFTED_KEY) if item != node_id]
    if node_id not in edited:
        edited.append(node_id)
    drafting[HAND_EDITED_KEY] = edited
    drafting[DRAFTED_KEY] = drafted
    goal.drafting = drafting


def mark_goals_drafted(goal: object, node_id: str) -> None:
    """The model wrote this lesson. A later hand edit is recorded separately."""
    drafting = dict(getattr(goal, "drafting", None) or {})
    drafted = _id_list(drafting, DRAFTED_KEY)
    edited = [item for item in _id_list(drafting, HAND_EDITED_KEY) if item != node_id]
    if node_id not in drafted:
        drafted.append(node_id)
    drafting[DRAFTED_KEY] = drafted
    drafting[HAND_EDITED_KEY] = edited
    goal.drafting = drafting


def lesson_hand_edited(goal: object, node: object) -> bool:
    """True when a creator edited this lesson, or it already has goals the drafter did not write."""
    node_id = str(getattr(node, "id", "") or "")
    drafting = getattr(goal, "drafting", None)
    if node_id and node_id in _id_list(drafting, HAND_EDITED_KEY):
        return True
    spec = getattr(node, "learning_spec", None)
    spec = spec if isinstance(spec, dict) else {}
    items = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    items = items if isinstance(items, list) else []
    question = str(spec.get("big_question") or "").strip()
    if (items or question) and node_id not in _id_list(drafting, DRAFTED_KEY):
        return True
    return False
