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
        "You write the outcomes and key items for one lesson of a children's course. You do not write activities, scripts or a list of steps.",
        "Write three to five must-have outcomes and at most two extras. One idea per outcome.",
        "Each outcome is one sentence in the child's words, starting with a verb that can be observed: name, explain, compare, predict, solve, choose, justify. Never \"understand\", \"know\", \"learn\" or \"appreciate\".",
        "Set depth from the verb: recall when naming or listing is enough, explain when the child should say why, use when the child should apply it on a new case. At least one outcome is explain or use.",
        "The grading line states what a correct answer contains. Each success check is one statement that can be tested alone against a child's answer. The author can leave the checks for you to fill.",
        "On each outcome and each key item, write three short lines: Basic, Deeper, and Expert. They describe how far into the same topic the child went, not how the answer was given. Basic is the high-level picture. Deeper names the causes, parts, or choices. Expert weighs readings, limits, or why the idea holds.",
        "Match the wording of those lines to the age band. A younger course still writes all three lines, so a child can stop at the high-level picture or keep digging.",
        "Set finish_depth from the age band: ages 9 to 11 Basic, ages 12 to 17 Deeper, adult or university Expert. The author can change it later.",
        "Write three to seven key items: short points the lesson must cover, such as ideas, names, or steps. They are teaching content, not a second scored list. Each key item has text plus Basic, Deeper, and Expert.",
        "Misconceptions are real, common errors for this topic. Leave the list empty rather than invent one.",
        "The big question is one the lesson answers. A hook is optional, a short question or fact that makes a child curious. At most two hooks.",
        "Do not write course outcomes. Do not write a fixed check.",
        "Use only facts you are sure of. Do not invent sources or quotations.",
    ]
)

_GOAL_KINDS = ("fact", "concept", "procedure", "cause", "judgement")
_DEPTHS = ("recall", "explain", "use")


def _object(properties: dict) -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": list(properties),
    }


def goals_schema(outcome_ids: list[str] | None = None, rule: dict | None = None) -> dict:
    """The version 2 learning_spec shape without material. Strict JSON schema, no maxItems."""
    del outcome_ids, rule
    misconception = _object({"id": {"type": "string"}, "text": {"type": "string"}})
    success = _object(
        {
            "line": {"type": "string"},
            "checks": {"type": "array", "items": {"type": "string"}},
        }
    )
    outcome = _object(
        {
            "id": {"type": "string"},
            "text": {"type": "string"},
            "kind": {"type": "string", "enum": list(_GOAL_KINDS)},
            "depth": {"type": "string", "enum": list(_DEPTHS)},
            "priority": {"type": "string", "enum": ["core", "stretch"]},
            "success": success,
            "skills": {"type": "array", "items": {"type": "string", "enum": list(SKILL_KEYS)}},
            "misconceptions": {"type": "array", "items": misconception},
            "basic": {"type": "string"},
            "deeper": {"type": "string"},
            "expert": {"type": "string"},
        }
    )
    key_item = _object(
        {
            "text": {"type": "string"},
            "basic": {"type": "string"},
            "deeper": {"type": "string"},
            "expert": {"type": "string"},
        }
    )
    return _object(
        {
            "version": {"type": "integer", "enum": [2]},
            "big_question": {"type": "string"},
            "hooks": {"type": "array", "items": {"type": "string"}},
            "finish_depth": {"type": "string", "enum": ["basic", "deeper", "expert"]},
            "outcomes": {"type": "array", "items": outcome},
            "key_items": {"type": "array", "items": key_item},
        }
    )


def goals_bundle(
    *,
    course: dict,
    node: dict,
    outcomes: list[dict] | None = None,
    rule: dict,
    position: str,
    model: str,
) -> dict:
    del outcomes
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
    ]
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
        f"Return {core_min} to {core_max} must-have outcomes, at most {stretch_max} extras, and three to seven key items."
    )
    return {
        "model": model,
        "system_prompt": "\n".join(lines),
        "user_prompt": "Write the outcomes and key items for this lesson.",
        "schema": goals_schema(),
    }


def clean_goals_result(result: object, outcomes: list[dict] | None, rule: dict, audience: object = None) -> dict:
    spec = store_spec(result, audience=audience)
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
