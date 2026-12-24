"""Turn a stored block course into a learning-goals course.

Existing block courses stay readable. Conversion writes outcomes and key items
from the lesson title, description, core truth, claims, and block text. Chat
sessions and messages are left in place.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.item_spec import spec_problems, store_spec
from app.models import KcGoal, KcNode

_SPACE = re.compile(r"\s+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def _trim(value: object) -> str:
    return _SPACE.sub(" ", str(value or "")).strip()


def _fit(text: object, low: int, high: int, pad: str) -> str:
    cleaned = _trim(text)
    filler = _trim(pad) or "this lesson"
    if not cleaned:
        cleaned = filler
    while len(cleaned) < low:
        cleaned = f"{cleaned} {filler}".strip()
    return cleaned[:high]


def _sentences(text: object) -> list[str]:
    cleaned = _trim(text)
    if not cleaned:
        return []
    return [part.strip() for part in _SENTENCE.split(cleaned) if part.strip()]


def _block_bits(blocks: object) -> list[str]:
    bits: list[str] = []
    if not isinstance(blocks, list):
        return bits
    for block in blocks:
        if not isinstance(block, dict):
            continue
        data = block.get("data") if isinstance(block.get("data"), dict) else {}
        for key in (
            "topic",
            "goal",
            "block_title",
            "summary_takeaway",
            "problem_statement",
            "question_stem",
            "central_dilemma",
            "invariant_principle",
            "core_truth",
            "correct_explanation",
            "solo_problem",
            "recall_prompt",
            "expected_fact",
            "prediction_question",
            "phenomenon_hook",
            "central_idea_question",
        ):
            value = _trim(data.get(key))
            if value:
                bits.append(value)
        topics = data.get("topics")
        if isinstance(topics, list):
            for topic in topics:
                if isinstance(topic, dict):
                    title = _trim(topic.get("title") or topic.get("explanation"))
                    if title:
                        bits.append(title)
    return bits


def _claim_bits(spec: object) -> list[str]:
    if not isinstance(spec, dict):
        return []
    claims = spec.get("claims") if isinstance(spec.get("claims"), list) else []
    bits = []
    for claim in claims:
        if isinstance(claim, dict):
            text = _trim(claim.get("statement") or claim.get("text"))
            if text:
                bits.append(text)
    return bits


def spec_from_block_lesson(node: KcNode, audience: object = None) -> dict:
    """A goals spec built from a stored block lesson. Always passes spec_problems."""
    title = _trim(node.title) or "this lesson"
    description = _trim(node.description)
    truth = _trim(node.core_truth)
    sources = [title, truth, description, *_claim_bits(node.mastery_spec), *_block_bits(node.blocks)]
    sources = [item for item in sources if item]
    idea = truth or description or title

    def outcome(index: int, verb: str, kind: str, level: int, body: str) -> dict:
        sentence = _fit(f"{verb} {body}", 8, 160, title)
        line = _fit(f"The answer {verb.lower()}s {idea}.", 8, 300, title)
        check = _fit(f"The learner can {verb.lower()} {title}.", 8, 200, title)
        basic_line = _fit(f"Give the big picture of {idea} in plain words.", 8, 300, title)
        deeper_line = _fit(f"Explain why {idea} works and use it on a new case.", 8, 300, title)
        expert_line = _fit(f"Name a limit or edge case of {idea} and explain why a common mistake fails.", 8, 300, title)
        return {
            "id": f"g{index}",
            "text": sentence,
            "kind": kind,
            "target_level": level,
            "priority": "core",
            "success": {"line": line, "checks": [check]},
            "skills": [],
            "misconceptions": [],
            "basic": basic_line,
            "deeper": deeper_line,
            "expert": expert_line,
        }

    outcomes = [
        outcome(1, "Explain", "concept", 2, idea),
        outcome(2, "Name", "fact", 1, f"the main idea in {title}"),
        outcome(3, "Use", "procedure", 3, f"{title} on a new example"),
    ]
    key_texts: list[str] = []
    for item in sources:
        for sentence in _sentences(item) or [item]:
            clipped = _fit(sentence, 3, 120, title)
            if clipped not in key_texts:
                key_texts.append(clipped)
            if len(key_texts) >= 7:
                break
        if len(key_texts) >= 7:
            break
    while len(key_texts) < 3:
        key_texts.append(_fit(f"Key point {len(key_texts) + 1} for {title}", 3, 120, title))
    key_items = []
    for text in key_texts[:7]:
        key_items.append(
            {
                "text": text,
                "basic": _fit(f"The big picture of {text} and what it means.", 8, 300, title),
                "deeper": _fit(f"Why {text} works and how to apply it in a new case.", 8, 300, title),
                "expert": _fit(f"Limits or edge cases of {text} and how to teach it clearly.", 8, 300, title),
            }
        )
    question = _fit(f"What is the main idea of {title}?", 8, 200, title)
    return store_spec(
        {
            "version": 2,
            "big_question": question,
            "hooks": [],
            "outcomes": outcomes,
            "key_items": key_items,
            "material": [],
        },
        audience=audience,
    )


def _lesson_ready(node: KcNode, goal: KcGoal) -> bool:
    spec = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
    return not spec_problems(spec, list(goal.outcomes or []), goal.done_rule or {})


def convert_block_course(db: Session, goal: KcGoal) -> bool:
    """Persist a goals course. Returns True when this call changed the stored course."""
    from app.kc import load_patches, load_targets

    targets = load_targets(db, goal)
    patches = load_patches(db, targets)
    nodes = [*targets, *patches]
    leftover_blocks = any(isinstance(node.blocks, list) and node.blocks for node in nodes)
    if (goal.lesson_format or "blocks") == "items" and not leftover_blocks:
        return False

    was_ready = bool(goal.ready)
    for node in nodes:
        if not _lesson_ready(node, goal):
            node.learning_spec = spec_from_block_lesson(node, audience=goal.audience)
            flag_modified(node, "learning_spec")
        node.blocks = []
        flag_modified(node, "blocks")
    goal.lesson_format = "items"
    goal.outcomes = []
    if was_ready and targets and all(_lesson_ready(node, goal) for node in targets):
        goal.ready = True
    elif was_ready:
        goal.ready = False
    db.flush()
    return True


def ensure_goals_course(db: Session, goal: KcGoal) -> KcGoal:
    convert_block_course(db, goal)
    return goal
