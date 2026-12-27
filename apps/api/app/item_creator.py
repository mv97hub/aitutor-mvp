"""Draft the learning goals for one lesson of a goals-format course.

The web app makes the model call. This module only builds the prompt bundle
and checks the reply.
"""

from __future__ import annotations

from app.block_catalog import SKILL_KEYS
from app.item_spec import depth_from_verb, done_rule_of, spec_problems, store_spec

HAND_EDITED_KEY = "goals_hand_edited"
DRAFTED_KEY = "goals_drafted"

GOALS_RULES = "\n".join(
    [
        "You write the outcomes and key items for one lesson of a learning-goals course. You do not write activities, scripts or a list of steps.",
        "Write three to five must-have outcomes and at most two extras. One idea per outcome.",
        "Each outcome is one sentence in the child's words (or the learner's own words for 18+ adult courses), starting with a verb that can be observed: name, explain, compare, predict, solve, choose, justify. Never \"understand\", \"know\", \"learn\" or \"appreciate\".",
        "Set depth from the verb: recall when naming or listing is enough, explain when the learner should say why, use when the learner should apply it on a new case.",
        "The grading line states what a correct answer contains. Each outcome needs one to three success checks. Each success check is one statement of 8 to 200 characters that can be tested alone against the learner's answer. Do not leave the checks empty.",
        "On each outcome and each key item, write three distinct short lines: Basic (Big Picture), Deeper (Why & Use), and Expert (Limits & Teach). They describe how far into the same topic the learner went, not how the answer was given. Basic is the plain-language core mental model and main parts. Deeper explains the mechanism, cause-and-effect, connections, or applies the idea to predict a new case. Expert tests boundary conditions or exceptions (when the simple rule bends or breaks), spots and refutes a common misconception, weighs trade-offs or assumptions, or teaches the idea clearly.",
        "Match the wording and Expert bar to the age band. For ages 6-8 and 9-11, keep Expert concrete and kid-friendly (such as spotting when a rule stops working, catching a silly or common mistake, or teaching a younger friend without jargon — never university-style literary critique). For ages 12-17, use realistic limits, hidden assumptions, trade-offs, and debugging misconceptions. For 18+ adult courses, use mature, peer-level real-world examples, boundary conditions, counterexamples, and principled synthesis with zero kid framing.",
        "Set finish_depth from the age band: ages 6-8 and 9-11 -> basic, ages 12-14, 15-17, and 18+ -> deeper (university/college -> expert). The author can always override finish_depth per lesson later.",
        "Write three to seven key items: short points the lesson must cover, such as ideas, names, or steps. They are teaching content, not a second scored list. Each key item has text plus Basic, Deeper, and Expert. Each key item text is 3 to 120 characters.",
        "Each outcome lists at most three thinking skills from: evidence, perspectives, causes, inquiry, errors, transfer, explaining, calibration.",
        "Misconceptions are real, common errors for this topic. Leave the list empty rather than invent one.",
        "The big question is one the lesson answers. Write two concrete, varied curiosity hooks: short intriguing questions about specific figures, stories, mechanisms, or surprising real-world examples from this topic (at most two hooks).",
        "Do not write course outcomes. Do not write a fixed check.",
        "Use only facts you are sure of. Do not invent sources or quotations.",
        "If the lesson asks the child to use a geographic map, propose one stored map: pick an outline from aegean, europe-1914, britain-india, ww2-theaters, pacific, mediterranean, or western-europe, or from an accepted crop outline id already on the course; name two to eight places with x and y from 0 to 100; add routes only from those places. If none of those outlines fit, leave proposed_map empty and map_ids empty, and set proposed_region to a short region name in words, such as East Asia or Japan. Do not invent a freehand coastline, SVG, image, or coastline path data. If the lesson does not ask for a map, leave proposed_map empty, proposed_region empty, and map_ids empty.",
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
            "map_ids": {"type": "array", "items": {"type": "string"}},
            "proposed_region": {"anyOf": [{"type": "null"}, {"type": "string"}]},
            "proposed_map": {
                "anyOf": [
                    {"type": "null"},
                    _object(
                        {
                            "id": {"type": "string"},
                            "title": {"type": "string"},
                            "outline": {"type": "string"},
                            "places": {
                                "type": "array",
                                "items": _object(
                                    {
                                        "id": {"type": "string"},
                                        "label": {"type": "string"},
                                        "x": {"type": "number"},
                                        "y": {"type": "number"},
                                    }
                                ),
                            },
                            "routes": {
                                "type": "array",
                                "items": _object(
                                    {
                                        "id": {"type": "string"},
                                        "label": {"type": "string"},
                                        "place_ids": {"type": "array", "items": {"type": "string"}},
                                    }
                                ),
                            },
                            "caption": {"type": "string"},
                        }
                    ),
                ]
            },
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
    siblings: list[dict] | None = None,
    builds_on: list[dict] | None = None,
    leads_to: list[dict] | None = None,
) -> dict:
    del outcomes
    audience = str(course.get("audience") or "").strip()
    lines = [
        GOALS_RULES,
        f"Course: {course.get('title') or ''}",
        f"Age band: {audience}",
    ]
    if audience == "18+":
        lines.append(
            "Adult course (18+): write outcomes, hooks, examples, misconceptions, and depth lines for adult learners in respectful, practical, peer-level language with no child framing."
        )
    lines.extend(
        [
            "Course brief:",
            str(course.get("brief") or ""),
            f"Lesson: {node.get('title') or ''}",
            f"Lesson description: {node.get('description') or ''}",
            "Prerequisites: " + (", ".join(node.get("prerequisites") or []) or "none"),
            f"Position: {position or 'not placed yet'}",
        ]
    )
    if builds_on:
        lines.append(
            "Builds on: "
            + ", ".join(f"{item.get('code')} ({item.get('title')})" for item in builds_on if isinstance(item, dict))
        )
    if leads_to:
        lines.append(
            "Leads to: "
            + ", ".join(f"{item.get('code')} ({item.get('title')})" for item in leads_to if isinstance(item, dict))
        )
    outlines = course.get("map_outlines") if isinstance(course.get("map_outlines"), list) else []
    if outlines:
        lines.append("Accepted crop outlines on this course. You may propose a map on one of these ids:")
        for item in outlines:
            if isinstance(item, dict):
                lines.append(f"- {item.get('id')}: {item.get('label') or item.get('region') or ''}".rstrip(": "))
    pending = course.get("pending_map_outline")
    if isinstance(pending, dict) and pending.get("status") == "pending":
        outline = pending.get("outline") if isinstance(pending.get("outline"), dict) else {}
        lines.append(
            "A Natural Earth crop is waiting for the creator to accept: "
            f"{outline.get('label') or pending.get('label') or 'region'}. "
            "Do not place labels on it yet. Leave proposed_map empty."
        )
    if siblings:
        lines.append("Other lessons:")
        for item in siblings:
            if isinstance(item, dict):
                lines.append(f"- {item.get('code')}: {item.get('title')} - {item.get('summary') or ''}".rstrip(" -"))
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


_BANNED_OPENERS = {
    "understand": "Explain",
    "know": "Explain",
    "learn": "Explain",
    "appreciate": "Explain",
    "be": "Explain",
    "become": "Explain",
}


def _clip(text: object, limit: int) -> str:
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) <= limit:
        return cleaned
    cut = cleaned[:limit].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut[:limit].rstrip()


def _filled_line(current: object, fallback: object, minimum: int = 8, maximum: int = 300) -> str:
    line = _clip(current, maximum)
    if len(line) >= minimum:
        return line
    filled = _clip(fallback, maximum)
    return filled if len(filled) >= minimum else line


def _rewrite_opener(sentence: str) -> str:
    words = sentence.split(" ", 1)
    if not words:
        return sentence
    opener = "".join(ch for ch in words[0] if ch.isalpha()).lower()
    replacement = _BANNED_OPENERS.get(opener)
    if not replacement:
        return sentence
    rest = words[1] if len(words) > 1 else ""
    return f"{replacement} {rest}".strip()


def _key_item_row(text: str, row: dict | None = None) -> dict:
    body = row if isinstance(row, dict) else {}
    return {
        "text": text,
        "basic": _filled_line(body.get("basic"), f"The big picture of {text} and what it means."),
        "deeper": _filled_line(body.get("deeper"), f"Why {text} works and how to use it in a new case."),
        "expert": _filled_line(body.get("expert"), f"When {text} hits a limit or edge case, and how to correct a common mistake."),
    }


def repair_goals_draft(spec: dict, rule: dict | None = None) -> dict:
    """Fix a model draft that is close enough to store. Hand edits stay strict."""
    filled = done_rule_of({"done_rule": rule} if isinstance(rule, dict) else {})
    repaired = dict(spec)
    repaired["version"] = 2
    hooks = repaired.get("hooks") if isinstance(repaired.get("hooks"), list) else []
    repaired["hooks"] = [_clip(item, 200) for item in hooks if _clip(item, 200)][:2]

    outcomes = []
    for item in repaired.get("outcomes") if isinstance(repaired.get("outcomes"), list) else []:
        if not isinstance(item, dict):
            continue
        row = dict(item)
        sentence = _clip(_rewrite_opener(_clip(row.get("text"), 160)), 160)
        if len(sentence) < 8:
            continue
        success = row.get("success") if isinstance(row.get("success"), dict) else {}
        line = _filled_line(success.get("line"), f"A correct answer covers {sentence}.")
        raw_checks = success.get("checks")
        if isinstance(raw_checks, str):
            raw_checks = [raw_checks]
        elif not isinstance(raw_checks, list):
            raw_checks = []
        checks = []
        for check in raw_checks:
            text = _clip(check.get("text") if isinstance(check, dict) else check, 200)
            if len(text) >= 8 and text not in checks:
                checks.append(text)
        if not checks:
            filled_check = _clip(line if len(line) >= 8 else sentence, 200)
            if len(filled_check) >= 8:
                checks = [filled_check]
        skills = []
        for skill in row.get("skills") if isinstance(row.get("skills"), list) else []:
            key = str(skill or "").strip()
            if key in SKILL_KEYS and key not in skills:
                skills.append(key)
        misconceptions = []
        for misconception in row.get("misconceptions") if isinstance(row.get("misconceptions"), list) else []:
            if not isinstance(misconception, dict):
                continue
            text = _clip(misconception.get("text"), 240)
            if len(text) < 8:
                continue
            misconceptions.append({"id": f"m{len(misconceptions) + 1}", "text": text})
        kind = str(row.get("kind") or "").strip()
        if kind not in _GOAL_KINDS:
            kind = "concept"
        level = row.get("target_level")
        if level not in (1, 2, 3):
            level = depth_from_verb(sentence)
        priority = str(row.get("priority") or "").strip()
        if priority not in ("core", "stretch"):
            priority = "core"
        basic_fallback = line or sentence
        topic_phrase = sentence.rstrip(".!?")
        deeper_fallback = f"Explain why {topic_phrase} works and apply it to a new example."
        expert_fallback = f"Identify a limit or edge case for {topic_phrase} and explain why a common mistake fails."
        outcomes.append(
            {
                **row,
                "text": sentence,
                "kind": kind,
                "target_level": level,
                "priority": priority,
                "success": {"line": line, "checks": checks[:3]},
                "skills": skills[:3],
                "misconceptions": misconceptions[:4],
                "basic": _filled_line(row.get("basic"), basic_fallback),
                "deeper": _filled_line(row.get("deeper"), deeper_fallback),
                "expert": _filled_line(row.get("expert"), expert_fallback),
            }
        )

    core_max = int(filled.get("core_max") or 5)
    stretch_max = int(filled.get("stretch_max") or 2)
    core = [item for item in outcomes if item.get("priority") != "stretch"]
    stretch = [item for item in outcomes if item.get("priority") == "stretch"]
    if len(core) > core_max:
        extra = core[core_max:]
        core = core[:core_max]
        stretch = extra + stretch
    repaired["outcomes"] = core + stretch[:stretch_max]
    for index, item in enumerate(repaired["outcomes"], start=1):
        item["id"] = f"g{index}"

    question = _clip(repaired.get("big_question"), 200)
    if len(question) < 8:
        seed = repaired["outcomes"][0]["text"] if repaired["outcomes"] else "this lesson"
        question = _clip(f"What should a child be able to do after {seed}?", 200)
        if len(question) < 8:
            question = "What does this lesson explain?"
    repaired["big_question"] = question

    key_items = []
    seen_keys: set[str] = set()
    for item in repaired.get("key_items") if isinstance(repaired.get("key_items"), list) else []:
        row = dict(item) if isinstance(item, dict) else {"text": item}
        text = _clip(row.get("text"), 120)
        if len(text) < 3 or text.lower() in seen_keys:
            continue
        seen_keys.add(text.lower())
        key_items.append(_key_item_row(text, row))
    if len(key_items) < 3:
        for item in repaired["outcomes"]:
            text = _clip(item.get("text"), 120)
            if len(text) < 3 or text.lower() in seen_keys:
                continue
            seen_keys.add(text.lower())
            key_items.append(_key_item_row(text))
            if len(key_items) >= 3:
                break
    repaired["key_items"] = key_items[:7]
    repaired.pop("material", None)
    repaired.pop("items", None)
    return repaired


def _prepare_goals_draft(result: object) -> object:
    """Keep success checks readable before the stored spec drops a non-list."""
    if not isinstance(result, dict):
        return result
    body = dict(result)
    key = "outcomes" if isinstance(body.get("outcomes"), list) else "items"
    rows = body.get(key)
    if not isinstance(rows, list):
        return body
    prepared = []
    for item in rows:
        if not isinstance(item, dict):
            prepared.append(item)
            continue
        row = dict(item)
        success = dict(row.get("success")) if isinstance(row.get("success"), dict) else {}
        checks = success.get("checks")
        if isinstance(checks, str):
            checks = [checks]
        elif isinstance(checks, list):
            checks = [entry.get("text") if isinstance(entry, dict) else entry for entry in checks]
        else:
            checks = []
        success["checks"] = checks
        row["success"] = success
        prepared.append(row)
    body[key] = prepared
    return body


def clean_goals_result(
    result: object,
    outcomes: list[dict] | None,
    rule: dict,
    audience: object = None,
    known_map_ids: set[str] | None = None,
) -> dict:
    spec = repair_goals_draft(
        store_spec(_prepare_goals_draft(result), audience=audience, known_map_ids=known_map_ids),
        rule,
    )
    problems = spec_problems(spec, outcomes, rule)
    if problems and spec.get("fixed_check"):
        stripped = dict(spec)
        stripped.pop("fixed_check", None)
        stripped_problems = spec_problems(stripped, outcomes, rule)
        if not stripped_problems:
            return stripped
        spec = stripped
        problems = stripped_problems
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
