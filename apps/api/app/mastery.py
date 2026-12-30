"""Mastery claims for one goals component.

Claims are observable statements. target_level is an integer from 0 to 3.
An empty spec means the component has no assigned mastery claims yet.
"""

from __future__ import annotations

import re

from app.goals_shapes import SKILL_KEYS

ARCHETYPES: tuple[str, ...] = (
    "procedural_conceptual",
    "causal_systems",
    "textual_interpretive",
    "factual_terminological",
    "normative_synthesis",
)

TARGET_LEVELS = (0, 1, 2, 3)
_CLAIM_ID = 80
_CLAIM_TEXT = 1000

DEFAULT_SKILLS: dict[str, tuple[str, ...]] = {
    "procedural_conceptual": ("transfer", "errors"),
    "causal_systems": ("causes", "explaining"),
    "textual_interpretive": ("evidence", "inquiry"),
    "factual_terminological": ("explaining", "calibration"),
    "normative_synthesis": ("perspectives", "inquiry"),
}

_TEXTUAL = re.compile(
    r"\bela\b|english language arts|reading comprehension|informational text|"
    r"close reading|\bliterature\b|\bpoem\b|\bpassage\b",
    re.IGNORECASE,
)
_FACTUAL = re.compile(r"\bvocabulary\b|\bdefinition\b|\bterminology\b|\bglossary\b|\bdefine\b", re.IGNORECASE)
_PROCEDURAL = re.compile(
    r"\bprocedure\b|\balgorithm\b|\bequation\b|\bcalculate\b|\bsolve\b|\bworked example\b",
    re.IGNORECASE,
)
_NORMATIVE = re.compile(r"\bethic|\bshould\b|\bdebate\b|\bpolicy\b|\bsynthesis\b|\bcapstone\b|\bargue\b", re.IGNORECASE)

_CLAIM_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "id": {"type": "string"},
        "statement": {"type": "string"},
        "skills": {"type": "array", "items": {"type": "string", "enum": list(SKILL_KEYS)}},
    },
    "required": ["id", "statement", "skills"],
}

MASTERY_SPEC_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "description": "Assigned before blocks. Claims are observable statements. target_level is 0 to 3.",
    "properties": {
        "archetype": {"type": "string", "enum": list(ARCHETYPES)},
        "claims": {"type": "array", "minItems": 2, "maxItems": 3, "items": _CLAIM_SCHEMA},
        "target_level": {"type": "integer", "minimum": 0, "maximum": 3},
        "skills": {"type": "array", "items": {"type": "string", "enum": list(SKILL_KEYS)}},
    },
    "required": ["archetype", "claims", "target_level", "skills"],
}


def _recipe_sentence() -> str:
    return (
        "Assign mastery_spec on each component. "
        f"archetype is one of: {', '.join(ARCHETYPES)}. "
        "claims are two or three observable statements of what the learner can do. "
        "Each claim has an id, a statement, and skills (zero or more of the eight skill keys that claim explicitly tests). "
        "target_level is an integer from 0 to 3. That is the only level. "
        f"skills lists which of these eight keys the component can feed: {', '.join(SKILL_KEYS)}."
    )


PLAN_RULES = _recipe_sentence()

UNIT_MASTERY_RULES = (
    "Confirm or revise mastery_spec before any block is chosen. "
    "A claim is an observable statement. target_level is an integer from 0 to 3. That is the only level. "
    "Do not write the block list in the description. Blocks are drafted from the archetype recipe after the claims."
)


def _squash(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def is_blank_spec(raw: object) -> bool:
    if raw is None or raw == {}:
        return True
    if not isinstance(raw, dict):
        return False
    if raw.get("archetype") or raw.get("claims"):
        return False
    if raw.get("skills"):
        return False
    level = raw.get("target_level")
    return level in (None, "")


def actionable_spec(spec: object) -> bool:
    """A spec that can draft a recipe. An empty object is not one."""
    if not isinstance(spec, dict):
        return False
    if spec.get("archetype") not in ARCHETYPES:
        return False
    claims = spec.get("claims")
    if not isinstance(claims, list) or not 2 <= len(claims) <= 3:
        return False
    if any(not isinstance(item, dict) or not _squash(item.get("statement")) for item in claims):
        return False
    return spec.get("target_level") in TARGET_LEVELS


def infer_archetype(title: str, summary: str = "", course_text: str = "", *, capstone: bool = False) -> str:
    """A deterministic archetype when the model left it out. No model call."""
    from app.kc_pipeline import course_is_ela

    blob = " ".join(str(part or "") for part in (title, summary, course_text))
    if course_is_ela(title, summary, course_text) or _TEXTUAL.search(blob):
        return "textual_interpretive"
    if _FACTUAL.search(blob):
        return "factual_terminological"
    if _PROCEDURAL.search(blob):
        return "procedural_conceptual"
    if capstone or _NORMATIVE.search(blob):
        return "normative_synthesis"
    return "causal_systems"


def _default_claims(title: str, summary: str) -> list[dict]:
    subject = _squash(title) or "this idea"
    return [
        {"id": "c1", "statement": f"Explain {subject} in their own words."},
        {"id": "c2", "statement": f"Use {subject} on a new example."},
    ]


def _clean_claim_skills(raw: object, *, repair: bool) -> list[str]:
    if not isinstance(raw, list):
        if repair:
            return []
        raise ValueError("claim skills is a list of the eight skill keys.")
    kept: list[str] = []
    for item in raw:
        key = _squash(item).lower().replace(" ", "_")
        if key in SKILL_KEYS and key not in kept:
            kept.append(key)
            continue
        if key and not repair:
            raise ValueError(f"{item!r} is not one of the eight skill keys.")
    return kept


def _claim_rows(raw: object, *, repair: bool, title: str, summary: str) -> list[dict]:
    rows: list[dict] = []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                statement = _squash(item.get("statement") if item.get("statement") is not None else item.get("text"))
                if len(statement) > _CLAIM_TEXT:
                    if not repair:
                        raise ValueError("A mastery claim is too long.")
                    statement = statement[:_CLAIM_TEXT].rstrip()
                if not statement:
                    if repair:
                        continue
                    raise ValueError("Each mastery claim needs a statement.")
                row: dict = {"id": _squash(item.get("id"))[:_CLAIM_ID], "statement": statement}
                if "skills" in item and item.get("skills") is not None:
                    row["skills"] = _clean_claim_skills(item.get("skills"), repair=repair)
                rows.append(row)
            elif isinstance(item, str) and repair:
                statement = _squash(item)[:_CLAIM_TEXT].rstrip()
                if statement:
                    rows.append({"id": "", "statement": statement})
            elif not repair:
                raise ValueError("Each mastery claim needs an id and a statement.")
    if repair:
        if len(rows) > 3:
            rows = rows[:3]
        used = {row["statement"].lower() for row in rows}
        for extra in _default_claims(title, summary):
            if len(rows) >= 2:
                break
            if extra["statement"].lower() not in used:
                rows.append(dict(extra))
                used.add(extra["statement"].lower())
        if len(rows) < 2:
            rows = _default_claims(title, summary)
    elif len(rows) < 2 or len(rows) > 5:
        raise ValueError("A component has two to five mastery claims.")
    seen: set[str] = set()
    for index, row in enumerate(rows, start=1):
        cid = row["id"]
        if repair:
            if not cid or cid in seen:
                cid = f"c{index}"
                while cid in seen:
                    cid = f"{cid}-x"
        elif not cid or cid in seen:
            raise ValueError("Each mastery claim needs its own id.")
        seen.add(cid)
        row["id"] = cid
    return rows


def _level(raw: object, *, repair: bool) -> int:
    value = raw.get("target_level") if isinstance(raw, dict) and "target_level" in raw else None
    if isinstance(value, bool) or not isinstance(value, int) or value not in TARGET_LEVELS:
        if repair:
            return 2
        raise ValueError("target_level is 0, 1, 2, or 3.")
    return value


def _skills(raw: object, archetype: str, *, repair: bool) -> list[str]:
    if not isinstance(raw, dict) or "skills" not in raw or raw.get("skills") is None:
        if repair:
            return list(DEFAULT_SKILLS[archetype])
        raise ValueError("mastery_spec names the skills this component can feed.")
    value = raw.get("skills")
    if not isinstance(value, list):
        if repair:
            return list(DEFAULT_SKILLS[archetype])
        raise ValueError("skills is a list of the eight skill keys.")
    kept: list[str] = []
    for item in value:
        key = _squash(item).lower().replace(" ", "_")
        if key in SKILL_KEYS and key not in kept:
            kept.append(key)
            continue
        if key and not repair:
            raise ValueError(f"{item!r} is not one of the eight skill keys.")
    if not kept and value and repair:
        return list(DEFAULT_SKILLS[archetype])
    return kept


def _named_archetype(raw: object) -> str:
    if not isinstance(raw, dict):
        return ""
    return _squash(raw.get("archetype"))


def parse_mastery_spec(raw: object) -> dict:
    """Keep a stored spec as it was written. A missing spec stays empty."""
    if is_blank_spec(raw):
        if raw is None or raw == {} or (isinstance(raw, dict) and not raw):
            return {}
        if isinstance(raw, dict):
            return {}
        raise ValueError("mastery_spec is an object.")
    if not isinstance(raw, dict):
        raise ValueError("mastery_spec is an object.")
    archetype = _named_archetype(raw)
    if archetype not in ARCHETYPES:
        raise ValueError("archetype is one of the five component archetypes.")
    return {
        "archetype": archetype,
        "claims": _claim_rows(raw.get("claims"), repair=False, title="", summary=""),
        "target_level": _level(raw, repair=False),
        "skills": _skills(raw, archetype, repair=False),
    }


def assign_mastery_spec(
    raw: object,
    *,
    title: str,
    summary: str = "",
    course_text: str = "",
    capstone: bool = False,
) -> dict:
    """The spec blueprint and unit generation store before any block list."""
    archetype = _named_archetype(raw)
    if archetype not in ARCHETYPES:
        archetype = infer_archetype(title, summary, course_text, capstone=capstone)
    claims_raw = raw.get("claims") if isinstance(raw, dict) else None
    return {
        "archetype": archetype,
        "claims": _claim_rows(claims_raw, repair=True, title=title, summary=summary),
        "target_level": _level(raw, repair=True),
        "skills": _skills(raw, archetype, repair=True),
    }


def spec_for_draft(raw: object, stored: object) -> dict:
    """The spec already assigned on the draft or the node. Never invent one here."""
    for candidate in (raw, stored):
        try:
            parsed = parse_mastery_spec(candidate)
        except ValueError:
            continue
        if actionable_spec(parsed):
            return parsed
    return {}


def claim_ids_of(block: object) -> list[str]:
    if not isinstance(block, dict):
        return []
    raw = block.get("claim_ids")
    if not isinstance(raw, list):
        return []
    kept: list[str] = []
    for item in raw:
        text = _squash(item)[:_CLAIM_ID]
        if text and text not in kept:
            kept.append(text)
    return kept


def stored_spec(node: object) -> dict:
    raw = getattr(node, "mastery_spec", None)
    try:
        return parse_mastery_spec(raw)
    except ValueError:
        return {}


def claim_skills(claim: dict, spec: dict) -> list[str]:
    """Skills listed on a single claim.

    If the claim explicitly carries a `skills` key (including `[]`), that list
    is authoritative. For existing F1 claims that predate per-claim `skills`,
    fall back to the component-level `mastery_spec.skills`.
    """
    if not isinstance(claim, dict):
        return []
    if "skills" in claim and claim.get("skills") is not None:
        raw = claim.get("skills")
    else:
        raw = spec.get("skills") if isinstance(spec, dict) else []
    if not isinstance(raw, list):
        return []
    kept: list[str] = []
    for item in raw:
        key = _squash(item).lower().replace(" ", "_")
        if key in SKILL_KEYS and key not in kept:
            kept.append(key)
    return kept


def spec_requested_skills(spec: object) -> list[str]:
    """Union of skills requested across all claims of an actionable mastery_spec."""
    if not actionable_spec(spec):
        return []
    assert isinstance(spec, dict)
    kept: list[str] = []
    for claim in spec.get("claims") or []:
        for key in claim_skills(claim, spec):
            if key not in kept:
                kept.append(key)
    return kept
