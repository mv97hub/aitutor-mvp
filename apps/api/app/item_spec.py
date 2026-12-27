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
SPEC_VERSION = 2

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
_DEPTH_WORDS = {"recall": 1, "explain": 2, "use": 3}
FINISH_DEPTHS = ("basic", "deeper", "expert")
_FINISH_DEPTH_WORDS = {
    "basic": "basic",
    "deeper": "deeper",
    "expert": "expert",
}
_DEPTH_LABELS = {"basic": "Basic", "deeper": "Deeper", "expert": "Expert"}
_DEPTH_SUBTITLES = {
    "basic": "Big Picture",
    "deeper": "Why & Use",
    "expert": "Limits & Teach",
}
_AGE_START = re.compile(r"(\d+)")
_RECALL_VERBS = frozenset(
    {"name", "identify", "list", "recall", "state", "label", "match", "tell", "choose", "select", "find"}
)
_USE_VERBS = frozenset(
    {
        "predict",
        "solve",
        "justify",
        "apply",
        "use",
        "design",
        "calculate",
        "plan",
        "decide",
        "evaluate",
    }
)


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


def depth_from_verb(sentence: str) -> int:
    """Recall, explain, or use, from the first verb of the outcome sentence."""
    word = _first_word(sentence)
    if word in _RECALL_VERBS:
        return 1
    if word in _USE_VERBS:
        return 3
    return 2


def depth_rank(value: object) -> int:
    """0 for not yet, then 1 Basic, 2 Deeper, 3 Expert."""
    if isinstance(value, bool):
        return 0
    if isinstance(value, int) and value in (1, 2, 3):
        return value
    word = _trim(value).lower()
    if word in _FINISH_DEPTH_WORDS:
        return FINISH_DEPTHS.index(_FINISH_DEPTH_WORDS[word]) + 1
    return 0


def depth_word(value: object) -> str:
    rank = depth_rank(value)
    if 1 <= rank <= 3:
        return FINISH_DEPTHS[rank - 1]
    return ""


def depth_label(value: object) -> str:
    return _DEPTH_LABELS.get(depth_word(value), "Not yet")


def depth_subtitle(value: object) -> str:
    return _DEPTH_SUBTITLES.get(depth_word(value), "")


def finish_depth_of(spec: object, audience: object = None) -> str:
    body = spec if isinstance(spec, dict) else {}
    return _finish_depth(body.get("finish_depth"), audience)


def finish_depth_from_audience(audience: object) -> str:
    """Finish depth drafted from the course audience. Ages 6-11 Basic, 12-17 and 18+ Deeper, university Expert."""
    text = _trim(audience).lower()
    if not text:
        return "basic"
    if any(word in text for word in ("university", "college", "undergrad")):
        return "expert"
    if "adult" in text:
        return "deeper"
    match = _AGE_START.search(text)
    if match:
        age = int(match.group(1))
        if age >= 12:
            return "deeper"
        return "basic"
    return "basic"


def _finish_depth(raw: object, audience: object = None) -> str:
    word = _trim(raw).lower()
    if word in _FINISH_DEPTH_WORDS:
        return _FINISH_DEPTH_WORDS[word]
    return finish_depth_from_audience(audience)


def _depth_line(raw: object) -> str:
    return _trim(raw)


def key_item_text(item: object) -> str:
    """Text of a key item, whether it is stored as a string or as an object."""
    if isinstance(item, dict):
        return _trim(item.get("text"))
    return _trim(item)


def _target_level(raw: object) -> object:
    if isinstance(raw, str):
        word = raw.strip().lower()
        if word in _DEPTH_WORDS:
            return _DEPTH_WORDS[word]
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    return raw


def _outcome_sentence(body: dict) -> str:
    """The child's sentence. Version 1 child text wins; an empty child text uses the statement."""
    for key in ("text", "child_text", "statement"):
        sentence = _trim(body.get(key))
        if sentence:
            return sentence
    return ""


def _clean_outcome(raw: object) -> dict:
    body = raw if isinstance(raw, dict) else {}
    skills_raw = body.get("skills") if isinstance(body.get("skills"), list) else []
    sentence = _outcome_sentence(body)
    depth_raw = body.get("depth") if body.get("depth") not in (None, "") else body.get("target_level")
    level = _target_level(depth_raw)
    if level not in (1, 2, 3) and sentence:
        level = depth_from_verb(sentence)
    kind = _trim(body.get("kind")) or "concept"
    priority = _trim(body.get("priority")) or "core"
    success = _clean_success(body.get("success"))
    basic = _depth_line(body.get("basic"))
    if not basic:
        basic = success["line"]
    return {
        "id": _trim(body.get("id")),
        "text": sentence,
        "kind": kind,
        "target_level": level,
        "priority": priority,
        "success": success,
        "skills": [_trim(item) for item in skills_raw if _trim(item)],
        "misconceptions": _clean_misconceptions(body.get("misconceptions")),
        "basic": basic,
        "deeper": _depth_line(body.get("deeper")),
        "expert": _depth_line(body.get("expert")),
    }


def _clean_key_item(raw: object) -> dict | None:
    if isinstance(raw, dict):
        text = _trim(raw.get("text"))
        if not text:
            return None
        return {
            "text": text,
            "basic": _depth_line(raw.get("basic")),
            "deeper": _depth_line(raw.get("deeper")),
            "expert": _depth_line(raw.get("expert")),
        }
    text = _trim(raw)
    if not text:
        return None
    return {"text": text, "basic": "", "deeper": "", "expert": ""}


def _clean_key_items(raw: object) -> list[dict]:
    if not isinstance(raw, list):
        return []
    rows: list[dict] = []
    for item in raw:
        cleaned = _clean_key_item(item)
        if cleaned:
            rows.append(cleaned)
    return rows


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


def _fixed_check_present(raw: object) -> bool:
    if not isinstance(raw, dict):
        return False
    if _trim(raw.get("question")):
        return True
    options = raw.get("options") if isinstance(raw.get("options"), list) else []
    return any(_trim(item) for item in options)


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


def _source_outcomes(body: dict) -> list:
    if isinstance(body.get("outcomes"), list):
        return body["outcomes"]
    if isinstance(body.get("items"), list):
        return body["items"]
    return []


def store_spec(raw: object, audience: object = None, known_map_ids: set[str] | None = None) -> dict:
    """Canonical version 2 spec for storage. Version 1 and today's shape convert on the way in."""
    from app.course_maps import clean_map_ids

    body = raw if isinstance(raw, dict) else {}
    if not body:
        return {}
    hooks_raw = body.get("hooks") if isinstance(body.get("hooks"), list) else []
    stored: dict[str, Any] = {
        "version": SPEC_VERSION,
        "big_question": _trim(body.get("big_question")),
        "hooks": [_trim(item) for item in hooks_raw if _trim(item)],
        "finish_depth": _finish_depth(body.get("finish_depth"), audience),
        "outcomes": [_clean_outcome(item) for item in _source_outcomes(body)],
        "key_items": _clean_key_items(body.get("key_items")),
        "material": _clean_material(body.get("material")),
        "map_ids": clean_map_ids(body.get("map_ids"), known_map_ids),
    }
    if _fixed_check_present(body.get("fixed_check")):
        stored["fixed_check"] = _clean_fixed_check(body.get("fixed_check"))
    return stored


def _alias_outcome(outcome: dict) -> dict:
    """Keep the version 1 names the turn loop and child screen still read."""
    sentence = _trim(outcome.get("text"))
    aliased = dict(outcome)
    aliased["statement"] = sentence
    aliased["child_text"] = sentence
    aliased["outcome_ids"] = []
    return aliased


def read_spec(raw: object, audience: object = None) -> dict:
    """Accept version 1, version 2, and the depth-line shape. Alias key items as strings for current readers."""
    stored = store_spec(raw, audience=audience)
    if not stored:
        return {
            "version": SPEC_VERSION,
            "big_question": "",
            "hooks": [],
            "finish_depth": _finish_depth("", audience),
            "outcomes": [],
            "key_items": [],
            "material": [],
            "map_ids": [],
            "items": [],
        }
    outcomes = [_alias_outcome(item) for item in stored.get("outcomes") or [] if isinstance(item, dict)]
    runtime = dict(stored)
    runtime["outcomes"] = outcomes
    runtime["items"] = outcomes
    runtime["key_items"] = [key_item_text(item) for item in stored.get("key_items") or [] if key_item_text(item)]
    if "fixed_check" not in runtime:
        runtime["fixed_check"] = _clean_fixed_check({})
    return runtime


def tutor_spec(raw: object, audience: object = None) -> dict:
    """Lesson spec for the tutor and the turn loop. Key items keep the three depth lines."""
    stored = store_spec(raw, audience=audience)
    if not stored:
        return {
            "version": SPEC_VERSION,
            "big_question": "",
            "hooks": [],
            "finish_depth": _finish_depth("", audience),
            "outcomes": [],
            "key_items": [],
            "material": [],
            "map_ids": [],
            "items": [],
        }
    outcomes = [_alias_outcome(item) for item in stored.get("outcomes") or [] if isinstance(item, dict)]
    runtime = dict(stored)
    runtime["outcomes"] = outcomes
    runtime["items"] = outcomes
    runtime["key_items"] = list(stored.get("key_items") or [])
    runtime["finish_depth"] = stored.get("finish_depth") or _finish_depth("", audience)
    if "fixed_check" not in runtime:
        runtime["fixed_check"] = _clean_fixed_check({})
    return runtime


def editor_spec(raw: object, audience: object = None) -> dict:
    """Lesson spec for the course creator. Key items stay objects with the three depth lines."""
    stored = store_spec(raw, audience=audience)
    if not stored:
        return {}
    runtime = read_spec(stored, audience=audience)
    runtime["key_items"] = list(stored.get("key_items") or [])
    runtime["finish_depth"] = stored.get("finish_depth") or _finish_depth("", audience)
    return runtime


def clean_spec(raw: object, audience: object = None) -> dict:
    """Trim strings and convert to version 2. Missing content stays missing."""
    return read_spec(raw, audience=audience)


def convert_spec(raw: object, audience: object = None) -> dict:
    """Stored conversion of a version 1, version 2, or depth-line lesson spec."""
    return store_spec(raw, audience=audience)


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
    """Readable problems in one lesson spec. Course outcomes are not required."""
    del outcomes
    filled = done_rule_of({"done_rule": rule} if isinstance(rule, dict) else rule)
    body = store_spec(spec) if isinstance(spec, dict) else {}
    problems: list[str] = []
    raw_version = spec.get("version") if isinstance(spec, dict) else None
    if raw_version not in (1, 2, None) and body:
        problems.append("The lesson spec version must be 1 or 2.")
    question = _trim(body.get("big_question"))
    if not 8 <= len(question) <= 200:
        problems.append("The big question must be 8 to 200 characters.")
    hooks = body.get("hooks") if isinstance(body.get("hooks"), list) else []
    if len(hooks) > 2:
        problems.append("A lesson can have at most two curiosity hooks.")
    key_items = body.get("key_items") if isinstance(body.get("key_items"), list) else []
    if not 3 <= len(key_items) <= 7:
        problems.append("A lesson needs three to seven key items.")
    else:
        for item in key_items:
            text = key_item_text(item)
            if not 3 <= len(text) <= 120:
                problems.append("Each key item must be 3 to 120 characters.")
                break
    items = body.get("outcomes") if isinstance(body.get("outcomes"), list) else []
    seen_ids: set[str] = set()
    core = 0
    stretch = 0
    core_ids: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            problems.append("Each outcome needs an object.")
            continue
        gid = _trim(item.get("id"))
        label = gid or "An outcome"
        if not _GOAL_ID.match(gid):
            problems.append(f"{label} needs an id like g1.")
        elif gid in seen_ids:
            problems.append(f"Outcome id {gid} is used twice.")
        else:
            seen_ids.add(gid)
        sentence = _trim(item.get("text"))
        if not 8 <= len(sentence) <= 160:
            problems.append(f"{label} needs a sentence of 8 to 160 characters.")
        elif _first_word(sentence) in _BANNED_FIRST_WORDS:
            problems.append(
                f"{label} needs a sentence that starts with an observable verb, not {_first_word(sentence)!r}."
            )
        if _trim(item.get("kind")) not in _GOAL_KINDS:
            problems.append(f"{label} needs a kind of fact, concept, procedure, cause or judgement.")
        level = item.get("target_level")
        if level not in (1, 2, 3):
            problems.append(f"{label} needs a depth of recall, explain or use.")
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
            problems.append(f"{label} needs a grading line of 8 to 300 characters.")
        if priority == "core":
            for field, name in (("basic", "Basic"), ("deeper", "Deeper"), ("expert", "Expert")):
                depth_line = _trim(item.get(field))
                if not 8 <= len(depth_line) <= 300:
                    article = "an" if name == "Expert" else "a"
                    problems.append(f"{label} needs {article} {name} line of 8 to 300 characters.")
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
    core_min = int(filled.get("core_min") or 3)
    core_max = int(filled.get("core_max") or 5)
    stretch_max = int(filled.get("stretch_max") or 2)
    if core < core_min:
        problems.append(f"A lesson needs {core_min} to {core_max} must-have outcomes.")
    elif core > core_max:
        problems.append(f"A lesson needs {core_min} to {core_max} must-have outcomes.")
    if stretch > stretch_max:
        problems.append(f"A lesson can have at most {stretch_max} extra outcomes.")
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
    if _fixed_check_present(body.get("fixed_check")):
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
            problems.append("The fixed check must name a must-have outcome.")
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
    """Readiness problems grouped by lesson. Course outcomes are not a required list."""
    rule = done_rule_of(goal)
    lessons = list(nodes or [])
    grouped: list[dict] = []
    course: list[str] = []
    if not lessons:
        course.append("The course has no components.")
    from app.course_maps import lesson_map_problems, map_catalog_problems
    from app.map_crop import outline_ids

    course_maps = getattr(goal, "maps", None) if not isinstance(goal, dict) else goal.get("maps")
    course_outlines = getattr(goal, "map_outlines", None) if not isinstance(goal, dict) else goal.get("map_outlines")
    course.extend(map_catalog_problems(course_maps, outline_ids(course_outlines)))
    for node in lessons:
        title = _node_title(node)
        spec = _node_spec(node)
        problems = list(spec_problems(spec, None, rule))
        problems.extend(lesson_map_problems(node, store_spec(spec) if spec else spec, course_maps))
        grouped.append({"id": _node_id(node), "title": title, "problems": problems})
    return {"lessons": grouped, "course": course}


def course_problems(goal: object, nodes: object) -> list[str]:
    """Course readiness. Each lesson problem names the lesson by title."""
    groups = course_problem_groups(goal, nodes)
    problems = list(groups["course"])
    for lesson in groups["lessons"]:
        title = lesson["title"]
        for issue in lesson["problems"]:
            problems.append(f"{title}: {issue}")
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
    """One mastery claim per must-have outcome."""
    body = read_spec(spec)
    claims: list[dict] = []
    for item in body.get("outcomes") or []:
        if not isinstance(item, dict):
            continue
        if _trim(item.get("priority")) != "core":
            continue
        claims.append(
            {
                "id": _trim(item.get("id")),
                "statement": _trim(item.get("text") or item.get("statement")),
                "skills": list(item.get("skills") or []),
            }
        )
    return claims


def spec_of_node(node: object) -> dict:
    spec = getattr(node, "learning_spec", None) if not isinstance(node, dict) else node.get("learning_spec")
    return spec if isinstance(spec, dict) else {}


def first_must_have_sentence(spec: object) -> str:
    body = read_spec(spec)
    for item in body.get("outcomes") or []:
        if isinstance(item, dict) and _trim(item.get("priority")) != "stretch":
            sentence = _trim(item.get("text") or item.get("child_text"))
            if sentence:
                return sentence
    return ""


def fixed_check_of(node: object) -> dict | None:
    spec = spec_of_node(node) if not isinstance(node, dict) or "learning_spec" in node or hasattr(node, "learning_spec") else node
    if isinstance(node, dict) and "fixed_check" in node and "learning_spec" not in node:
        spec = node
    body = store_spec(spec) if spec else {}
    check = body.get("fixed_check")
    if not isinstance(check, dict) or not _trim(check.get("question")):
        return None
    return {
        "question": _trim(check.get("question")),
        "options": [_trim(item) for item in (check.get("options") or [])],
        "answer_index": check.get("answer_index"),
        "item_id": _trim(check.get("item_id")),
    }


def downgrade_spec(raw: object) -> dict:
    """Rebuild a version 1 spec from version 2. Course outcomes are not restored."""
    stored = store_spec(raw)
    if not stored:
        return {}
    items = []
    for item in stored.get("outcomes") or []:
        if not isinstance(item, dict):
            continue
        sentence = _trim(item.get("text"))
        items.append(
            {
                "id": _trim(item.get("id")),
                "statement": sentence,
                "child_text": sentence,
                "kind": _trim(item.get("kind")),
                "target_level": item.get("target_level"),
                "priority": _trim(item.get("priority")),
                "success": item.get("success") if isinstance(item.get("success"), dict) else {"line": "", "checks": []},
                "skills": list(item.get("skills") or []),
                "misconceptions": list(item.get("misconceptions") or []),
                "outcome_ids": [],
            }
        )
    body = {
        "version": 1,
        "big_question": stored.get("big_question") or "",
        "hooks": list(stored.get("hooks") or []),
        "items": items,
        "key_items": [key_item_text(item) for item in stored.get("key_items") or [] if key_item_text(item)],
        "material": list(stored.get("material") or []),
        "fixed_check": stored.get("fixed_check")
        if isinstance(stored.get("fixed_check"), dict)
        else {"question": "", "options": [], "answer_index": 0, "item_id": ""},
    }
    return body


def strip_depth_fields(raw: object) -> dict:
    """Today's version 2 shape: string key items, no depth lines, no finish depth."""
    stored = store_spec(raw)
    if not stored:
        return {}
    outcomes = []
    for item in stored.get("outcomes") or []:
        if not isinstance(item, dict):
            continue
        row = dict(item)
        row.pop("basic", None)
        row.pop("deeper", None)
        row.pop("expert", None)
        outcomes.append(row)
    body = {
        "version": SPEC_VERSION,
        "big_question": stored.get("big_question") or "",
        "hooks": list(stored.get("hooks") or []),
        "outcomes": outcomes,
        "key_items": [key_item_text(item) for item in stored.get("key_items") or [] if key_item_text(item)],
        "material": list(stored.get("material") or []),
    }
    if isinstance(stored.get("fixed_check"), dict):
        body["fixed_check"] = stored["fixed_check"]
    return body
