"""Learning-goal specs: defaults, cleaning, and the problems a course author can fix.

This module reads no database. It imports only the standard library and the
block catalog, so a goals lesson can be checked before any turn loop exists.
"""

from __future__ import annotations

import re
from typing import Any

from app.block_catalog import BLOCK_DATA_SCHEMAS, SKILL_KEYS

LESSON_FORMATS = ("blocks", "items")
STEERING_MODES = ("free_chat_scored", "tutor_proposes")
DEFAULT_STEERING_MODE = "tutor_proposes"
BUILT_STEERING_MODES = ("tutor_proposes",)

_DONE_RULE_DEFAULTS = {
    "version": 1,
    "core_min": 3,
    "core_max": 5,
    "stretch_max": 2,
    "default_target_level": 2,
    "wonder_turns": 2,
    "turn_box": 30,
}
_GOAL_KINDS = ("fact", "concept", "procedure", "cause", "judgement")
_BANNED_FIRST_WORDS = ("understand", "know", "learn", "appreciate", "be", "become")
_MATERIAL_TYPES = ("passage_ela", "worked_example", "case_study", "mcq")
_GOAL_ID = re.compile(r"^g\d+$")
_MISCONCEPTION_ID = re.compile(r"^m\d+$")
_SPACE = re.compile(r"\s+")


def _trim(value: object) -> str:
    return _SPACE.sub(" ", str(value or "")).strip()


def _first_word(text: str) -> str:
    word = text.split(" ", 1)[0] if text else ""
    return re.sub(r"[^A-Za-z]", "", word).lower()


def steering_mode_of(value: object) -> str:
    """A stored or imported steering mode. A missing value takes the default."""
    mode = _trim(value) or DEFAULT_STEERING_MODE
    if mode not in STEERING_MODES:
        raise ValueError("Steering mode is free_chat_scored or tutor_proposes.")
    return mode


def done_rule_of(goal: object) -> dict:
    """The course done rule with every missing key filled from the defaults."""
    raw = goal.get("done_rule") if isinstance(goal, dict) else getattr(goal, "done_rule", None)
    filled = dict(_DONE_RULE_DEFAULTS)
    if isinstance(raw, dict):
        for key, default in _DONE_RULE_DEFAULTS.items():
            if key in raw and raw[key] is not None:
                filled[key] = raw[key]
            else:
                filled[key] = default
    return filled


def clean_outcomes(raw: object) -> list[dict]:
    """Trim outcome text and assign o1… to entries that have no id."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError("Outcomes are a list.")
    cleaned: list[dict] = []
    used: set[str] = set()
    pending: list[tuple[int, str, str]] = []
    for index, item in enumerate(raw, start=1):
        if isinstance(item, str):
            text = _trim(item)
            oid = ""
        elif isinstance(item, dict):
            text = _trim(item.get("text"))
            oid = _trim(item.get("id"))
        else:
            raise ValueError("Each outcome needs text.")
        if not text:
            raise ValueError("Each outcome needs text.")
        pending.append((index, oid, text))
        if oid:
            used.add(oid)
    next_n = 1
    for _index, oid, text in pending:
        if not oid:
            while f"o{next_n}" in used:
                next_n += 1
            oid = f"o{next_n}"
            used.add(oid)
            next_n += 1
        cleaned.append({"id": oid, "text": text})
    return cleaned


def _clean_success(raw: object) -> dict:
    body = raw if isinstance(raw, dict) else {}
    checks_raw = body.get("checks") if isinstance(body.get("checks"), list) else []
    return {
        "line": _trim(body.get("line")),
        "checks": [_trim(item) for item in checks_raw],
    }


def _clean_misconceptions(raw: object) -> list[dict]:
    if not isinstance(raw, list):
        return []
    rows: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        rows.append({"id": _trim(item.get("id")), "text": _trim(item.get("text"))})
    return rows


def _clean_item(raw: object) -> dict:
    body = raw if isinstance(raw, dict) else {}
    skills_raw = body.get("skills") if isinstance(body.get("skills"), list) else []
    outcomes_raw = body.get("outcome_ids") if isinstance(body.get("outcome_ids"), list) else []
    level = body.get("target_level")
    return {
        "id": _trim(body.get("id")),
        "statement": _trim(body.get("statement")),
        "child_text": _trim(body.get("child_text")),
        "kind": _trim(body.get("kind")),
        "target_level": level if isinstance(level, int) and not isinstance(level, bool) else level,
        "priority": _trim(body.get("priority")),
        "success": _clean_success(body.get("success")),
        "skills": [_trim(item) for item in skills_raw if _trim(item)],
        "misconceptions": _clean_misconceptions(body.get("misconceptions")),
        "outcome_ids": [_trim(item) for item in outcomes_raw if _trim(item)],
    }


def _clean_material(raw: object) -> list[dict]:
    if not isinstance(raw, list):
        return []
    rows: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        item_ids = item.get("item_ids") if isinstance(item.get("item_ids"), list) else []
        data = item.get("data") if isinstance(item.get("data"), dict) else {}
        rows.append(
            {
                "id": _trim(item.get("id")),
                "type": _trim(item.get("type")),
                "item_ids": [_trim(entry) for entry in item_ids if _trim(entry)],
                "data": dict(data),
            }
        )
    return rows


def _clean_fixed_check(raw: object) -> dict:
    body = raw if isinstance(raw, dict) else {}
    options_raw = body.get("options") if isinstance(body.get("options"), list) else []
    index = body.get("answer_index")
    return {
        "question": _trim(body.get("question")),
        "options": [_trim(item) for item in options_raw],
        "answer_index": index if isinstance(index, int) and not isinstance(index, bool) else index,
        "item_id": _trim(body.get("item_id")),
    }


def clean_spec(raw: object) -> dict:
    """Trim strings and drop unknown keys. Missing content stays missing."""
    body = raw if isinstance(raw, dict) else {}
    hooks_raw = body.get("hooks") if isinstance(body.get("hooks"), list) else []
    items_raw = body.get("items") if isinstance(body.get("items"), list) else []
    version = body.get("version")
    cleaned: dict[str, Any] = {
        "version": version,
        "big_question": _trim(body.get("big_question")),
        "hooks": [_trim(item) for item in hooks_raw],
        "items": [_clean_item(item) for item in items_raw],
        "material": _clean_material(body.get("material")),
        "fixed_check": _clean_fixed_check(body.get("fixed_check")),
    }
    return cleaned


def _schema_problems(value: object, schema: object, path: str) -> list[str]:
    if not isinstance(schema, dict):
        return []
    variants = schema.get("anyOf")
    if isinstance(variants, list):
        for variant in variants:
            if not _schema_problems(value, variant, path):
                return []
        return [f"{path} does not match the block data schema."]
    kind = schema.get("type")
    if isinstance(kind, list):
        if value is None and "null" in kind:
            return []
        for item in kind:
            if item != "null":
                return _schema_problems(value, {**schema, "type": item}, path)
        return [f"{path} does not match the block data schema."]
    if kind == "object":
        if not isinstance(value, dict):
            return [f"{path} needs an object."]
        problems: list[str] = []
        properties = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        required = schema.get("required") if isinstance(schema.get("required"), list) else []
        if schema.get("additionalProperties") is False:
            extra = [key for key in value if key not in properties]
            if extra:
                problems.append(f"{path} has an unknown field {extra[0]!r}.")
        for key in required:
            if key not in value:
                problems.append(f"{path} is missing {key}.")
        for key, child in properties.items():
            if key in value:
                problems.extend(_schema_problems(value[key], child, f"{path}.{key}"))
        return problems
    if kind == "array":
        if not isinstance(value, list):
            return [f"{path} needs a list."]
        problems = []
        min_items = schema.get("minItems")
        max_items = schema.get("maxItems")
        if isinstance(min_items, int) and len(value) < min_items:
            problems.append(f"{path} needs at least {min_items} entries.")
        if isinstance(max_items, int) and len(value) > max_items:
            problems.append(f"{path} has more than {max_items} entries.")
        item_schema = schema.get("items")
        for index, item in enumerate(value):
            problems.extend(_schema_problems(item, item_schema, f"{path}[{index}]"))
        return problems
    if kind == "string":
        if not isinstance(value, str):
            return [f"{path} needs text."]
        problems = []
        max_length = schema.get("maxLength")
        if isinstance(max_length, int) and len(value) > max_length:
            problems.append(f"{path} is longer than {max_length} characters.")
        enum = schema.get("enum")
        if isinstance(enum, list) and value not in enum:
            problems.append(f"{path} is not one of the allowed values.")
        return problems
    if kind == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            return [f"{path} needs a whole number."]
        problems = []
        minimum = schema.get("minimum")
        maximum = schema.get("maximum")
        if isinstance(minimum, int) and value < minimum:
            problems.append(f"{path} is below {minimum}.")
        if isinstance(maximum, int) and value > maximum:
            problems.append(f"{path} is above {maximum}.")
        return problems
    if kind == "boolean":
        if not isinstance(value, bool):
            return [f"{path} needs true or false."]
        return []
    if kind == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return [f"{path} needs a number."]
        return []
    return []


def spec_problems(spec: object, outcomes: object, rule: object) -> list[str]:
    """Readable problems in one lesson spec. Outcome ids are skipped when outcomes is None."""
    filled = done_rule_of({"done_rule": rule} if isinstance(rule, dict) else rule)
    body = spec if isinstance(spec, dict) else {}
    problems: list[str] = []
    if body.get("version") != 1:
        problems.append("The lesson spec version must be 1.")
    question = _trim(body.get("big_question"))
    if not 8 <= len(question) <= 200:
        problems.append("The big question must be 8 to 200 characters.")
    hooks = body.get("hooks") if isinstance(body.get("hooks"), list) else []
    if not 1 <= len(hooks) <= 2:
        problems.append("A lesson needs one or two curiosity hooks.")
    items = body.get("items") if isinstance(body.get("items"), list) else []
    seen_ids: set[str] = set()
    core = 0
    stretch = 0
    outcome_ids = None
    if outcomes is not None:
        rows = outcomes if isinstance(outcomes, list) else []
        outcome_ids = {_trim(item.get("id") if isinstance(item, dict) else "") for item in rows}
        outcome_ids.discard("")
    core_ids: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            problems.append("Each goal needs an object.")
            continue
        gid = _trim(item.get("id"))
        label = gid or "A goal"
        if not _GOAL_ID.match(gid):
            problems.append(f"{label} needs an id like g1.")
        elif gid in seen_ids:
            problems.append(f"Goal id {gid} is used twice.")
        else:
            seen_ids.add(gid)
        statement = _trim(item.get("statement"))
        if not 12 <= len(statement) <= 240:
            problems.append(f"{label} needs a statement of 12 to 240 characters.")
        elif _first_word(statement) in _BANNED_FIRST_WORDS:
            problems.append(
                f"{label} needs a statement that starts with an observable verb, not {_first_word(statement)!r}."
            )
        child = _trim(item.get("child_text"))
        if not 8 <= len(child) <= 160:
            problems.append(f"{label} needs child text of 8 to 160 characters.")
        if _trim(item.get("kind")) not in _GOAL_KINDS:
            problems.append(f"{label} needs a kind of fact, concept, procedure, cause or judgement.")
        level = item.get("target_level")
        if level not in (1, 2, 3):
            problems.append(f"{label} needs a target level of 1, 2 or 3.")
        priority = _trim(item.get("priority"))
        if priority not in ("core", "stretch"):
            problems.append(f"{label} needs a priority of core or stretch.")
        elif priority == "core":
            core += 1
            if gid:
                core_ids.add(gid)
        else:
            stretch += 1
        success = item.get("success") if isinstance(item.get("success"), dict) else {}
        line = _trim(success.get("line"))
        if not 8 <= len(line) <= 300:
            problems.append(f"{label} needs a success line of 8 to 300 characters.")
        checks = success.get("checks") if isinstance(success.get("checks"), list) else []
        if not 1 <= len(checks) <= 3:
            problems.append(f"{label} needs one to three success checks.")
        else:
            for check in checks:
                text = _trim(check)
                if not 8 <= len(text) <= 200:
                    problems.append(f"{label} needs each success check to be 8 to 200 characters.")
                    break
        skills = item.get("skills") if isinstance(item.get("skills"), list) else []
        if len(skills) > 3:
            problems.append(f"{label} lists more than three thinking skills.")
        for skill in skills:
            if _trim(skill) not in SKILL_KEYS:
                problems.append(f"{label} names a skill that is not one of the eight thinking skills.")
                break
        misconceptions = item.get("misconceptions") if isinstance(item.get("misconceptions"), list) else []
        if len(misconceptions) > 4:
            problems.append(f"{label} lists more than four misconceptions.")
        seen_m: set[str] = set()
        for misconception in misconceptions:
            if not isinstance(misconception, dict):
                problems.append(f"{label} has a misconception that is not an object.")
                continue
            mid = _trim(misconception.get("id"))
            text = _trim(misconception.get("text"))
            if not _MISCONCEPTION_ID.match(mid):
                problems.append(f"{label} needs each misconception id to look like m1.")
            elif mid in seen_m:
                problems.append(f"{label} uses misconception id {mid} twice.")
            else:
                seen_m.add(mid)
            if not 8 <= len(text) <= 240:
                problems.append(f"{label} needs each misconception text to be 8 to 240 characters.")
        goal_outcomes = item.get("outcome_ids") if isinstance(item.get("outcome_ids"), list) else []
        if not goal_outcomes:
            problems.append(f"{label} needs at least one outcome id.")
        elif outcome_ids is not None:
            for oid in goal_outcomes:
                if _trim(oid) not in outcome_ids:
                    problems.append(f"{label} names outcome {_trim(oid)!r}, which is not on this course.")
                    break
    core_min = int(filled.get("core_min") or 3)
    core_max = int(filled.get("core_max") or 5)
    stretch_max = int(filled.get("stretch_max") or 2)
    if core < core_min:
        problems.append(f"A lesson needs {core_min} to {core_max} must-have goals.")
    elif core > core_max:
        problems.append(f"A lesson needs {core_min} to {core_max} must-have goals.")
    if stretch > stretch_max:
        problems.append(f"A lesson can have at most {stretch_max} extra goals.")
    material = body.get("material") if isinstance(body.get("material"), list) else []
    if len(material) > 4:
        problems.append("A lesson can have at most four pieces of authored material.")
    for entry in material:
        if not isinstance(entry, dict):
            problems.append("Each material entry needs an id, a type, goal ids and data.")
            continue
        mid = _trim(entry.get("id")) or "Material"
        kind = _trim(entry.get("type"))
        if kind not in _MATERIAL_TYPES:
            problems.append(f"{mid} needs a type of passage_ela, worked_example, case_study or mcq.")
            continue
        data = entry.get("data") if isinstance(entry.get("data"), dict) else None
        if data is None:
            problems.append(f"{mid} needs a data object.")
            continue
        schema_issues = _schema_problems(data, BLOCK_DATA_SCHEMAS.get(kind) or {}, f"{mid} data")
        if schema_issues:
            problems.append(f"{mid} data does not pass the {kind} block check.")
        item_ids = entry.get("item_ids") if isinstance(entry.get("item_ids"), list) else []
        for item_id in item_ids:
            if _trim(item_id) not in seen_ids:
                problems.append(f"{mid} names goal {_trim(item_id)!r}, which is not on this lesson.")
                break
    check = body.get("fixed_check") if isinstance(body.get("fixed_check"), dict) else {}
    question = _trim(check.get("question"))
    options = check.get("options") if isinstance(check.get("options"), list) else []
    trimmed_options = [_trim(item) for item in options]
    if not 8 <= len(question) <= 240:
        problems.append("The fixed check needs a question of 8 to 240 characters.")
    if not 3 <= len(trimmed_options) <= 4:
        problems.append("The fixed check needs three or four options.")
    elif len({item.lower() for item in trimmed_options}) != len(trimmed_options):
        problems.append("The fixed check needs distinct options.")
    elif any(not item for item in trimmed_options):
        problems.append("The fixed check needs every option to have text.")
    index = check.get("answer_index")
    if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(trimmed_options):
        problems.append("The fixed check answer_index is out of range.")
    item_id = _trim(check.get("item_id"))
    if item_id not in core_ids:
        problems.append("The fixed check must name a must-have goal.")
    return problems


def _node_title(node: object) -> str:
    return _trim(getattr(node, "title", None) or (node.get("title") if isinstance(node, dict) else "") or "Lesson")


def _node_id(node: object) -> str:
    raw = getattr(node, "id", None) if not isinstance(node, dict) else node.get("id")
    return str(raw or "")


def _node_spec(node: object) -> dict:
    spec = getattr(node, "learning_spec", None) if not isinstance(node, dict) else node.get("learning_spec")
    return spec if isinstance(spec, dict) else {}


def course_problem_groups(goal: object, nodes: object) -> dict:
    """Readiness problems grouped by lesson, plus the course-level lines."""
    outcomes_raw = goal.get("outcomes") if isinstance(goal, dict) else getattr(goal, "outcomes", None)
    try:
        outcomes = clean_outcomes(outcomes_raw or [])
    except ValueError as exc:
        outcomes = []
        course = [str(exc)]
    else:
        course = []
    if not 3 <= len(outcomes) <= 6:
        course.append("A goals course needs three to six outcomes.")
    rule = done_rule_of(goal)
    lessons = list(nodes or [])
    served: set[str] = set()
    grouped: list[dict] = []
    for node in lessons:
        title = _node_title(node)
        spec = _node_spec(node)
        problems = list(spec_problems(spec, outcomes, rule))
        items = spec.get("items") if isinstance(spec.get("items"), list) else []
        for item in items:
            if not isinstance(item, dict):
                continue
            if _trim(item.get("priority")) != "core":
                continue
            for oid in item.get("outcome_ids") or []:
                served.add(_trim(oid))
        check = spec.get("fixed_check") if isinstance(spec.get("fixed_check"), dict) else {}
        if not _trim(check.get("question")):
            problems.append("The lesson needs its fixed check.")
        grouped.append({"id": _node_id(node), "title": title, "problems": problems})
    for outcome in outcomes:
        if outcome["id"] not in served:
            course.append(f"Outcome {outcome['id']} is not served by any must-have goal.")
    return {"lessons": grouped, "course": course}


def course_problems(goal: object, nodes: object) -> list[str]:
    """The four course-level rules. Each lesson problem names the lesson by title."""
    groups = course_problem_groups(goal, nodes)
    problems = [line for line in groups["course"] if not str(line).startswith("Outcome ")]
    for lesson in groups["lessons"]:
        title = lesson["title"]
        for issue in lesson["problems"]:
            problems.append(f"{title}: {issue}")
    for line in groups["course"]:
        if str(line).startswith("Outcome "):
            problems.append(line)
    return problems


def required_kinds(target_level: int) -> tuple[str, ...]:
    if target_level == 1:
        return ("check",)
    if target_level == 2:
        return ("check", "own_words")
    if target_level == 3:
        return ("new_case",)
    return ()


def derive_claims(spec: object) -> list[dict]:
    """One mastery claim per must-have goal."""
    body = spec if isinstance(spec, dict) else {}
    claims: list[dict] = []
    for item in body.get("items") or []:
        if not isinstance(item, dict):
            continue
        if _trim(item.get("priority")) != "core":
            continue
        claims.append(
            {
                "id": _trim(item.get("id")),
                "statement": _trim(item.get("statement")),
                "skills": list(item.get("skills") or []),
            }
        )
    return claims


def fixed_check_of(node: object) -> dict | None:
    spec = getattr(node, "learning_spec", None) if not isinstance(node, dict) else node.get("learning_spec")
    if not isinstance(spec, dict):
        return None
    check = spec.get("fixed_check")
    if not isinstance(check, dict) or not _trim(check.get("question")):
        return None
    return {
        "question": _trim(check.get("question")),
        "options": [_trim(item) for item in (check.get("options") or [])],
        "answer_index": check.get("answer_index"),
        "item_id": _trim(check.get("item_id")),
    }
