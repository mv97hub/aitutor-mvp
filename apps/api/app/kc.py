"""Knowledge-component courses, drafts, and the kid tutor loop.

A studio chat can draft. Nothing from that chat is stored until push.
An edit replaces one component. Kid chat, the catalog, and CreateCourse
do not call this module.
"""

from __future__ import annotations

import json
import logging
import math
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import and_, delete, func, or_, select

from app.ai_safety import safety_counts
from sqlalchemy.orm import Session, selectinload

from app.learn_stars import child_status_label, empty_stars, explorer_progress, stars_from_units
from app.token_usage import session_token_usage
from app.tutor_profile import (
    PROFILE_ID,
    effective_kc_tutor_config,
    get_profile_by_id_or_slug,
    load_profile,
    normalize_avatar_preset,
    resolve_active_profile,
)
from app.kc_pipeline import absorb_description_syllabus, clean_intake, note_missing_paste
from app.kc_standards import component_standards, paste_count, read_statements, statements_from_intake, syllabus_statements
from app.models import (
    DEFAULT_TUTOR_DESCRIPTION,
    KcCourseRun,
    KcCreatorMessage,
    KcEdge,
    KcGoal,
    KcMessage,
    KcModelPrompt,
    KcNode,
    KcSession,
    KcState,
    KcTesterNote,
    Student,
    TutorProfile,
    effective_child_profile,
)
from app.turn_receipt import claim_speech, seal_receipt, speech_commit_owner
from app.present import student_out

logger = logging.getLogger(__name__)

AUDIENCES = ("6-8", "9-11", "12-14", "15-17", "18+")
KINDS = ("mastery", "time_boxed", "curiosity")
KC_TYPES = ("factual", "procedural", "conceptual", "causal", "synthesis")
TYPE_KEYS = {
    "factual": ("fact", "retrieval_question"),
    "procedural": ("steps", "blanked_step", "solo_problem", "solo_check"),
    "conceptual": ("case_a", "case_b", "prediction", "rule", "transfer_case"),
    "causal": ("decision_point", "flawed_claim", "causal_chain", "counterfactual"),
    "synthesis": ("mixes", "faulty_plan"),
}
FINAL_STEP = {"factual": 0, "procedural": 2, "conceptual": 2, "causal": 2, "synthesis": 0}
ENCOMPASS_WEIGHT = 0.25
CARD_LABELS = {
    "fastest": "Fastest path",
    "patch": "Foundation patch",
    "stretch": "Stretch",
}
# Balances a later admin page can change. They stay in this module until that page exists.
OPEN_ANSWER_MIN = 2
PHRASE_WHOLE_WORD_MAX = 4
PHRASE_CONTAINED_MIN = 8
PHRASE_NUMBER_MAX_WORDS = 8
PHRASE_WORD_FLOOR = 3
PHRASE_ALL_WORDS_MIN = 3
PHRASE_SHARE = 0.6
NEGATION_WORDS = ("not", "never", "no", "isnt", "doesnt", "dont", "cannot", "cant")
KNOWN_STABILITY = 1.0
PASS_SCORE = 100
MISS_SCORE = 0
CARD_LIMIT = 3
SYNTHESIS_CONCEPTUAL_MIN = 2
BLANK_MARKER = "___"
EMPTY_FACT_QUESTION = "What is the fact?"
WORKED_LEAD = "Here is the worked example."
WORKED_ASK = "What did this example do?"
FADED_ASK = "Fill the blank step."
EMPTY_SOLO = "Solve it on your own."
CONTRAST_LEAD = "Look at the contrast."
CONTRAST_ASK = "What is different?"
RULE_ASK = "State the rule."
STAKE_ASK = "What is at stake?"
CLAIM_LEAD = "Mark this claim:"
DEFEND_ASK = "Defend the causal chain."
CAUSAL_PASS_PHRASES = ("wrong", "flawed", "false", "not true", "no")
CAUSAL_MARK_LABEL = "This claim is flawed"
CAUSAL_HOLD_LABEL = "This claim holds"
MIX_JOINER = " and "
EMPTY_MIX = "two earlier components"
ROOKIE_LEAD = "A rookie mixes"
ROOKIE_SAYS = "and says:"
ROOKIE_ASK = "Correct the plan."
FACTUAL_PASS = "Yes. {body}"
SYNTHESIS_PASS = "Yes. The plan that holds is: {body}"
OTHER_PASS = "That holds. {body}"
MISS_REPLY = "Not yet. {truth} That explanation is the one retry. Answer this same step again."
MISCONCEPTION_TAIL = "The next card opens that component."
SAVED_NOTE = "The draft was saved."
FIELD_LABELS = {
    "fact": "Fact",
    "retrieval_question": "Retrieval question",
    "steps": "Worked steps",
    "blanked_step": "Blanked step",
    "solo_problem": "Solo problem",
    "solo_check": "Solo check",
    "case_a": "Case one",
    "case_b": "Case two",
    "prediction": "Prediction",
    "rule": "Rule",
    "decision_point": "Decision point",
    "flawed_claim": "Flawed claim",
    "causal_chain": "Causal chain",
    "mixes": "Mixes",
    "faulty_plan": "Rookie's faulty plan",
    "transfer_case": "Transfer case",
    "counterfactual": "Counterfactual",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid(value: object) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(str(value))


def slug_code(title: str, taken: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or "component"
    code = base
    number = 2
    while code in taken:
        suffix = f"-{number}"
        code = f"{base[: 40 - len(suffix)]}{suffix}"
        number += 1
    return code


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _negated(text: str) -> bool:
    pattern = "|".join(re.escape(word) for word in NEGATION_WORDS)
    return bool(re.search(rf"\b({pattern})\b", text))


def matches_phrase(answer: str, phrase: str) -> bool:
    normalized_answer = _norm(answer)
    normalized_phrase = _norm(phrase)
    if not normalized_answer or not normalized_phrase:
        return False
    if len(normalized_phrase) <= PHRASE_WHOLE_WORD_MAX:
        return bool(re.search(rf"\b{re.escape(normalized_phrase)}\b", normalized_answer))
    if normalized_phrase in normalized_answer:
        return True
    if len(normalized_answer) >= PHRASE_CONTAINED_MIN and normalized_answer in normalized_phrase:
        return True
    phrase_numbers = re.findall(r"\d+", normalized_phrase)
    answer_numbers = re.findall(r"\d+", normalized_answer)
    if (
        phrase_numbers
        and set(phrase_numbers) <= set(answer_numbers)
        and len(normalized_answer.split()) <= PHRASE_NUMBER_MAX_WORDS
    ):
        return True
    answer_words = [word for word in normalized_answer.split() if len(word) > PHRASE_WORD_FLOOR]
    if len(answer_words) >= PHRASE_ALL_WORDS_MIN and all(word in normalized_phrase for word in answer_words):
        return True
    phrase_words = [word for word in normalized_phrase.split() if len(word) > PHRASE_WORD_FLOOR]
    if not phrase_words:
        return False
    hits = sum(1 for word in phrase_words if word in normalized_answer)
    return hits >= max(1, math.ceil(PHRASE_SHARE * len(phrase_words)))


def matches_wrong(answer: str, wrong_move: str) -> bool:
    normalized_answer = _norm(answer)
    wrong = _norm(wrong_move)
    if not normalized_answer or not wrong:
        return False
    if _negated(normalized_answer) and not _negated(wrong):
        return False
    if wrong in normalized_answer:
        return True
    words = wrong.split()
    if len(words) < 2:
        return False
    position = 0
    for word in words:
        found = normalized_answer.find(word, position)
        if found < 0:
            return False
        position = found + len(word)
    return True


def _clean_codes(values: object) -> list[str]:
    if not isinstance(values, list):
        return []
    codes: list[str] = []
    for item in values:
        code = str(item).strip()
        if code and code not in codes:
            codes.append(code)
    return codes


def _clean_rubric(values: object) -> list[str]:
    if not isinstance(values, list):
        raise HTTPException(status_code=422, detail="Rubric checks are a list.")
    checks = [str(item).strip() for item in values if str(item).strip()]
    if len(checks) > 16:
        raise HTTPException(status_code=422, detail="A component has at most sixteen rubric checks.")
    return checks


def _clean_misconceptions(values: object) -> list[dict]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise HTTPException(status_code=422, detail="Misconceptions are a list.")
    signatures = []
    for item in values:
        if not isinstance(item, dict):
            raise HTTPException(status_code=422, detail="A misconception needs a wrong move and a component.")
        wrong = str(item.get("wrong_move") or "").strip()
        broken = str(item.get("broken_kc") or "").strip()
        if not wrong and not broken:
            continue
        if not wrong:
            raise HTTPException(
                status_code=422,
                detail="A misconception needs a wrong move and the component that is broken.",
            )
        signatures.append({"wrong_move": wrong, "broken_kc": broken})
    return signatures




def _course_or_404(db: Session, course_id: uuid.UUID) -> KcGoal:
    goal = db.get(KcGoal, course_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="That course is not in the studio.")
    return goal

def _node_or_404(db: Session, node_id: uuid.UUID) -> KcNode:
    node = db.get(KcNode, node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="That component is not on file.")
    try:
        course_of_node(db, node)
    except HTTPException:
        pass
    return node


def _student_or_404(db: Session, student_id: uuid.UUID) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="That child is not on the roster.")
    return student


def _nodes_by_code(db: Session) -> dict[str, KcNode]:
    return {node.code: node for node in db.scalars(select(KcNode))}


def _target_ids(goal: KcGoal) -> list[str]:
    return [str(item) for item in (goal.target_kc_ids or [])]


def load_targets(db: Session, goal: KcGoal) -> list[KcNode]:
    nodes = []
    for item in _target_ids(goal):
        node = db.get(KcNode, _uuid(item))
        if node is not None:
            nodes.append(node)
    return nodes


def _referenced_codes(nodes: list[KcNode]) -> set[str]:
    codes: set[str] = set()
    for node in nodes:
        codes.update(_clean_codes(node.prerequisite_codes))
        codes.update(_clean_codes(node.encompasses_codes))
        for item in node.misconceptions or []:
            if isinstance(item, dict) and item.get("broken_kc"):
                codes.add(str(item["broken_kc"]))
        mixes = (node.type_fields or {}).get("mixes") or []
        if isinstance(mixes, list):
            codes.update(str(item) for item in mixes if str(item).strip())
    return codes


def load_patches(db: Session, targets: list[KcNode]) -> list[KcNode]:
    target_ids = {node.id for node in targets}
    by_code = _nodes_by_code(db)
    patches: list[KcNode] = []
    seen: set[uuid.UUID] = set()
    for code in _referenced_codes(targets):
        node = by_code.get(code)
        if node is None or node.id in target_ids or node.id in seen:
            continue
        seen.add(node.id)
        patches.append(node)
    if target_ids:
        edge_ids = set()
        edges = db.scalars(
            select(KcEdge).where(or_(KcEdge.from_kc.in_(target_ids), KcEdge.to_kc.in_(target_ids)))
        )
        for edge in edges:
            edge_ids.add(edge.from_kc)
            edge_ids.add(edge.to_kc)
        for node_id in edge_ids:
            if node_id in target_ids or node_id in seen:
                continue
            node = db.get(KcNode, node_id)
            if node is None:
                continue
            seen.add(node.id)
            patches.append(node)
    return patches


def _blueprint_spec(goal: KcGoal, code: str) -> dict:
    from app.kc_pipeline import components_of
    from app.mastery import parse_mastery_spec

    blueprint = goal.blueprint if isinstance(goal.blueprint, dict) else {}
    for row in components_of(blueprint):
        if row.get("code") != code:
            continue
        try:
            return parse_mastery_spec(row.get("mastery_spec"))
        except ValueError:
            return {}
    return {}


def _stored_spec(node: KcNode) -> dict:
    from app.mastery import stored_spec

    return stored_spec(node)


def _public_learning_spec(node: KcNode, audience: object = None) -> dict:
    from app.item_spec import editor_spec

    spec = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
    if not spec:
        return {}
    return editor_spec(spec, audience=audience)


def _public_video_links(node: KcNode) -> list[str]:
    from app.video_links import stored_video_links

    return stored_video_links(getattr(node, "video_links", None))


def _summary(node: KcNode, *, target: bool) -> dict:
    return {
        "id": str(node.id),
        "code": node.code,
        "title": node.title,
        "kc_type": node.kc_type,
        "target": target,
    }


def _detail(node: KcNode, *, target: bool, codes: set[str], audience: object = None) -> dict:
    from app.kc_model import clean_pairs

    body = _summary(node, target=target)
    body.update(
        {
            "description": node.description or "",
            "outline": node.outline or "",
            "topics": clean_pairs(node.topics),
            "core_truth": node.core_truth or "",
            "rubric": list(node.rubric or []),
            "misconceptions": list(node.misconceptions or []),
            "standards": [str(code) for code in (node.standards or []) if str(code).strip()],
            "prerequisite_codes": list(node.prerequisite_codes or []),
            "encompasses_codes": list(node.encompasses_codes or []),
            "type_fields": dict(node.type_fields or {}),
            "mastery_spec": _stored_spec(node),
            "learning_spec": _public_learning_spec(node, audience=audience),
            "video_links": _public_video_links(node),
            "marked_complete": bool(node.marked_complete),
            "missing": gaps_for(node, codes),
            "history": node.history or "",
        }
    )
    return body


def node_out(db: Session, node: KcNode, *, target: bool = True) -> dict:
    audience = None
    try:
        goal, _ordered = course_of_node(db, node)
        audience = goal.audience
    except HTTPException:
        audience = None
    return _detail(node, target=target, codes=set(_nodes_by_code(db)), audience=audience)



def course_out(db: Session, goal: KcGoal) -> dict:
    targets = load_targets(db, goal)
    patches = load_patches(db, targets)
    codes = set(_nodes_by_code(db))
    return {
        "id": str(goal.id),
        "code": goal.code,
        "title": goal.title,
        "description": goal.description or "",
        "audience": goal.audience,
        "kind": goal.kind,
        "minutes": goal.minutes,
        "intake": clean_intake(goal.intake),
        "brief": goal.brief or "",
        "standards": read_course_standards(goal),
        "ready": goal.ready,
        "published_at": _iso(goal.published_at),
        "history": goal.history or "",
        "updated_at": goal.updated_at.isoformat(),
        "lesson_format": "items",
        "steering_mode": goal.steering_mode or "tutor_proposes",
        "outcomes": list(goal.outcomes or []),
        "done_rule": dict(goal.done_rule or {}),
        "maps": __import__("app.course_maps", fromlist=["check_course_maps"]).check_course_maps(getattr(goal, "maps", None)),
        "map_outlines": __import__("app.map_crop", fromlist=["check_course_outlines"]).check_course_outlines(
            getattr(goal, "map_outlines", None)
        ),
        "pending_map_outline": __import__("app.map_crop", fromlist=["check_pending_outline"]).check_pending_outline(
            getattr(goal, "pending_map_outline", None)
        ),
        "components": [_detail(node, target=True, codes=codes, audience=goal.audience) for node in targets],
        "patches": [_detail(node, target=False, codes=codes, audience=goal.audience) for node in patches],
    }


def gaps_for(node: KcNode, codes: set[str]) -> list[str]:
    from app.item_spec import spec_problems

    missing: list[str] = []
    spec = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
    missing.extend(spec_problems(spec, None, {}))
    if any(code not in codes for code in _clean_codes(node.prerequisite_codes)):
        missing.append("a prerequisite that does not exist")
    if any(code not in codes for code in _clean_codes(node.encompasses_codes)):
        missing.append("an encompasses edge that does not exist")
    return missing


def readiness_problems(db: Session, goal: KcGoal) -> list[str]:
    from app.item_spec import course_problems

    problems = course_problems(goal, load_targets(db, goal))
    codes = set(_nodes_by_code(db))
    for node in load_targets(db, goal):
        for gap in gaps_for(node, codes):
            line = f"{node.title}: {gap}"
            if gap in {"a prerequisite that does not exist", "an encompasses edge that does not exist"} and line not in problems:
                problems.append(line)
    return problems


def readiness_groups(db: Session, goal: KcGoal) -> dict:
    """The same readiness problems, grouped by lesson so the course page can link each one."""
    from app.item_spec import course_problem_groups

    groups = course_problem_groups(goal, load_targets(db, goal))
    codes = set(_nodes_by_code(db))
    by_id = {str(node.id): node for node in load_targets(db, goal)}
    for lesson in groups["lessons"]:
        node = by_id.get(str(lesson.get("id") or ""))
        if node is None:
            continue
        for gap in gaps_for(node, codes):
            if gap in {"a prerequisite that does not exist", "an encompasses edge that does not exist"} and gap not in lesson["problems"]:
                lesson["problems"].append(gap)
    return {"ready": bool(goal.ready), "lessons": groups["lessons"], "course": groups["course"]}

def goals_draft_state(db: Session, goal: KcGoal) -> dict:
    """Which goals lessons the drafter may write, and which a creator has edited by hand."""
    from app.item_creator import lesson_hand_edited
    from app.item_spec import done_rule_of, spec_problems

    lessons = []
    for node in load_targets(db, goal):
        spec = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
        problems = spec_problems(spec, list(goal.outcomes or []), done_rule_of(goal))
        lessons.append(
            {
                "id": str(node.id),
                "code": node.code,
                "title": node.title,
                "hand_edited": lesson_hand_edited(goal, node),
                "written": not problems,
                "problems": problems,
            }
        )
    return {"lessons": lessons}


def goals_check(db: Session, node: KcNode) -> dict:
    from app.item_spec import done_rule_of, spec_problems

    goal, _ordered = course_of_node(db, node)
    spec = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
    problems = spec_problems(spec, list(goal.outcomes or []), done_rule_of(goal))
    return {"problems": problems, "written": not problems}


def _unready(db: Session, node_id: uuid.UUID) -> None:
    for goal in db.scalars(select(KcGoal)):
        if str(node_id) in _target_ids(goal) and goal.ready:
            goal.ready = False
            goal.updated_at = _now()


def _validate_course_fields(
    *,
    title: str,
    audience: str,
    kind: str,
    minutes: int | None,
) -> None:
    if not title.strip():
        raise HTTPException(status_code=422, detail="Name the course.")
    if audience not in AUDIENCES:
        raise HTTPException(status_code=422, detail="Audience is 6-8, 9-11, 12-14, 15-17, or 18+.")
    if kind not in KINDS:
        raise HTTPException(status_code=422, detail="Kind is mastery, time_boxed, or curiosity.")
    if minutes is not None and minutes <= 0:
        raise HTTPException(status_code=422, detail="Minutes are a positive number or left blank.")


def _clean_course_intake(raw: object) -> dict:
    try:
        return clean_intake(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc



def create_course(
    db: Session,
    *,
    title: str,
    description: str,
    audience: str,
    kind: str,
    minutes: int | None,
    code: str | None,
    intake: dict | None = None,
    lesson_format: str = "items",
) -> KcGoal:
    if lesson_format != "items":
        raise HTTPException(status_code=422, detail="Lesson format is items.")
    _validate_course_fields(title=title, audience=audience, kind=kind, minutes=minutes)
    cleaned_intake = _clean_course_intake(intake)
    original = (description or "").strip()
    source_before = str(cleaned_intake.get("source_text") or "").strip()
    stored_description, cleaned_intake = absorb_description_syllabus(original, cleaned_intake)
    source_after = str(cleaned_intake.get("source_text") or "").strip()
    copied = (
        paste_count(original, syllabus=True) >= 2
        and source_after != source_before
        and paste_count(source_after, syllabus=True) >= 2
    )
    standards = statements_from_intake(cleaned_intake)
    if not standards and copied:
        filled = syllabus_statements(source_after)
        if filled:
            standards = filled
    taken = set(_nodes_by_code(db)) | {goal.code for goal in db.scalars(select(KcGoal))}
    chosen = (code or "").strip() or slug_code(title, taken)
    if db.scalar(select(KcGoal).where(KcGoal.code == chosen)) is not None:
        raise HTTPException(status_code=409, detail="A course already uses that code.")
    goal = KcGoal(
        code=chosen,
        title=title.strip(),
        description=stored_description,
        audience=audience,
        kind=kind,
        minutes=minutes,
        target_kc_ids=[],
        ready=False,
        intake=cleaned_intake,
        standards=standards,
        lesson_format="items",
    )
    db.add(goal)
    db.flush()
    return goal

def _brief_signature(goal: KcGoal) -> str:
    """The intake the brief was written from. A change means the brief is out of date."""
    return json.dumps(
        [goal.title, goal.description or "", goal.audience, goal.kind, goal.minutes, clean_intake(goal.intake)],
        sort_keys=True,
    )


def update_course(db: Session, goal: KcGoal, body: dict) -> KcGoal:
    title = str(body.get("title", goal.title))
    audience = str(body.get("audience", goal.audience))
    kind = str(body.get("kind", goal.kind))
    if "minutes" in body:
        minutes = body["minutes"]
    else:
        minutes = goal.minutes
    _validate_course_fields(title=title, audience=audience, kind=kind, minutes=minutes)
    before = _brief_signature(goal)
    goal.title = title.strip()
    original = str(body.get("description", goal.description) or "").strip()
    goal.audience = audience
    goal.kind = kind
    goal.minutes = minutes
    if "intake" in body and body["intake"] is not None:
        incoming = body["intake"] if isinstance(body["intake"], dict) else {}
        current = goal.intake if isinstance(goal.intake, dict) else {}
        # A partial intake must not drop a saved paste the caller did not send.
        # A paste the caller clears is remembered, so the blueprint does not plan Standard.
        goal.intake = note_missing_paste(clean_intake(current), _clean_course_intake({**current, **incoming}))
    intake_now = clean_intake(goal.intake)
    source_before = str(intake_now.get("source_text") or "").strip()
    stored_description, intake_now = absorb_description_syllabus(original, intake_now)
    goal.description = stored_description
    goal.intake = intake_now
    source_after = str(intake_now.get("source_text") or "").strip()
    copied = (
        paste_count(original, syllabus=True) >= 2
        and source_after != source_before
        and paste_count(source_after, syllabus=True) >= 2
    )
    if _brief_signature(goal) != before and (goal.brief or goal.blueprint or goal.drafting or goal.standards):
        goal.brief = ""
        goal.blueprint = {}
        goal.drafting = {}
        goal.standards = statements_from_intake(clean_intake(goal.intake))
    if copied and not read_statements(goal.standards):
        filled = syllabus_statements(source_after)
        if filled:
            goal.standards = filled
    goal.updated_at = _now()
    db.flush()
    return goal


def read_course_standards(goal: KcGoal) -> list[dict]:
    return read_statements(goal.standards)


def _pushed_standards(goal: KcGoal, item: dict) -> list[str]:
    try:
        codes, _extension = component_standards(
            item.get("standards"), read_statements(goal.standards), str(item.get("title") or "A component")
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return codes


def push_course(db: Session, goal: KcGoal, components: list[dict]) -> KcGoal:
    if not components:
        raise HTTPException(status_code=422, detail="Push a list of components.")
    by_code = _nodes_by_code(db)
    on_course = set(_target_ids(goal))
    ordered: list[str] = []
    remap: dict[str, str] = {}
    pushed: list[tuple[KcNode, list[str] | None]] = []
    for item in components:
        if not isinstance(item, dict):
            raise HTTPException(status_code=422, detail="Each component needs a title.")
        title = str(item.get("title") or "").strip()
        if not title:
            raise HTTPException(status_code=422, detail="Each component needs a title.")
        requested = str(item.get("code") or "").strip()
        code = requested or slug_code(title, set(by_code))
        node = by_code.get(code)
        if node is not None and str(node.id) not in on_course and (node.kc_type or (node.core_truth or "").strip()):
            code = slug_code(title, set(by_code))
            node = None
        description, outline, topics, write_fields = _course_topic_fields(item)
        spec = _pushed_spec(item)
        if node is None:
            node = KcNode(
                code=code,
                title=title,
                description=description,
                outline=outline,
                topics=topics,
                blocks=[],
                mastery_spec=spec,
                standards=_pushed_standards(goal, item),
            )
            db.add(node)
            db.flush()
            by_code[code] = node
        else:
            node.title = title
            if description:
                node.description = description
            if write_fields:
                node.outline = outline
                node.topics = topics
            if "mastery_spec" in item:
                node.mastery_spec = spec
            node.standards = _pushed_standards(goal, item)
            node.updated_at = _now()
        spec_now = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
        if not spec_now.get("outcomes"):
            node.blocks = []
        if requested:
            remap[requested] = code
        needs = item.get("prerequisite_codes")
        pushed.append((node, _clean_codes(needs) if isinstance(needs, list) else None))
        if str(node.id) not in ordered:
            ordered.append(str(node.id))
    for node, needs in pushed:
        if needs is None:
            continue
        node.prerequisite_codes = [remap.get(code, code) for code in needs if remap.get(code, code) != node.code]
        _sync_edges(db, node)
    goal.target_kc_ids = ordered
    goal.ready = False
    goal.updated_at = _now()
    drafting = dict(goal.drafting or {})
    if drafting:
        drafting["pushed"] = True
        goal.drafting = drafting
    db.flush()
    return goal


def add_component(db: Session, goal: KcGoal, title: str) -> KcNode:
    cleaned = title.strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="Name the component.")
    by_code = _nodes_by_code(db)
    node = KcNode(code=slug_code(cleaned, set(by_code)), title=cleaned)
    db.add(node)
    db.flush()
    goal.target_kc_ids = [*_target_ids(goal), str(node.id)]
    goal.ready = False
    goal.updated_at = _now()
    db.flush()
    return node


def rename_component(db: Session, node: KcNode, title: str) -> KcNode:
    cleaned = title.strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="Name the component.")
    node.title = cleaned
    node.updated_at = _now()
    db.flush()
    return node


def reorder_course(db: Session, goal: KcGoal, ids: list[str]) -> KcGoal:
    current = _target_ids(goal)
    if sorted(ids) != sorted(current) or len(ids) != len(current):
        raise HTTPException(status_code=422, detail="Reorder uses the components already on the course.")
    goal.target_kc_ids = list(ids)
    goal.updated_at = _now()
    db.flush()
    return goal


def delete_node(db: Session, node: KcNode) -> None:
    code = node.code
    for other in db.scalars(select(KcNode).where(KcNode.id != node.id)):
        prerequisites = [item for item in _clean_codes(other.prerequisite_codes) if item != code]
        encompasses = [item for item in _clean_codes(other.encompasses_codes) if item != code]
        if prerequisites != _clean_codes(other.prerequisite_codes) or encompasses != _clean_codes(other.encompasses_codes):
            other.prerequisite_codes = prerequisites
            other.encompasses_codes = encompasses
            other.updated_at = _now()
            _sync_edges(db, other)
    node_id = str(node.id)
    for goal in db.scalars(select(KcGoal)):
        remaining = [item for item in _target_ids(goal) if item != node_id]
        if remaining != _target_ids(goal):
            goal.target_kc_ids = remaining
            goal.ready = False
            goal.updated_at = _now()
    db.delete(node)
    db.flush()


def _check_delete_password(password: str) -> None:
    """The same password the quest-course delete page already uses."""
    import hmac

    from app.studio import DELETE_PASSWORD

    if not isinstance(password, str) or not hmac.compare_digest(password, DELETE_PASSWORD):
        raise HTTPException(status_code=422, detail="The password is wrong.")


def _ids_on_other_courses(db: Session, goal_id: uuid.UUID) -> set[uuid.UUID]:
    found: set[uuid.UUID] = set()
    for other in db.scalars(select(KcGoal).where(KcGoal.id != goal_id)):
        other_targets = load_targets(db, other)
        for node in other_targets + load_patches(db, other_targets):
            found.add(node.id)
    return found


def delete_kc_course(db: Session, goal: KcGoal, password: str) -> None:
    """Delete one KC course and the components that belong only to it."""
    _check_delete_password(password)
    remove_kc_course(db, goal)


def remove_kc_course(db: Session, goal: KcGoal) -> None:
    """Remove the course row and its own components. The caller decides who may do this."""
    targets = load_targets(db, goal)
    patches = load_patches(db, targets)
    keep = _ids_on_other_courses(db, goal.id)
    for node in [*targets, *patches]:
        if node.id not in keep:
            delete_node(db, node)
    db.delete(goal)
    db.flush()


def _sync_edges(db: Session, node: KcNode) -> None:
    db.execute(
        delete(KcEdge).where(
            or_(
                and_(KcEdge.to_kc == node.id, KcEdge.kind == "prerequisite_of"),
                and_(KcEdge.from_kc == node.id, KcEdge.kind == "encompasses"),
            )
        )
    )
    db.flush()
    by_code = _nodes_by_code(db)
    for code in _clean_codes(node.prerequisite_codes):
        other = by_code.get(code)
        if other is None or other.id == node.id:
            continue
        db.add(KcEdge(from_kc=other.id, to_kc=node.id, kind="prerequisite_of", weight=1))
    for code in _clean_codes(node.encompasses_codes):
        other = by_code.get(code)
        if other is None or other.id == node.id:
            continue
        db.add(
            KcEdge(from_kc=node.id, to_kc=other.id, kind="encompasses", weight=ENCOMPASS_WEIGHT)
        )
    db.flush()



def _pushed_spec(item: dict) -> dict:
    from app.mastery import parse_mastery_spec

    if "mastery_spec" not in item:
        return {}
    try:
        return parse_mastery_spec(item.get("mastery_spec"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def apply_component(db: Session, node: KcNode, body: dict) -> KcNode:
    """Replace this component and the edges it owns. Other components stay."""
    if isinstance(body.get("mastery_spec"), dict):
        from app.mastery import parse_mastery_spec

        try:
            node.mastery_spec = parse_mastery_spec(body.get("mastery_spec"))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    if "title" in body and str(body.get("title") or "").strip():
        node.title = str(body["title"]).strip()
    _assign_topic_fields(node, body)
    node.core_truth = str(body.get("core_truth") or "").strip()
    node.blocks = []
    if body.get("rubric") is not None:
        node.rubric = _clean_rubric(body.get("rubric") or [])
    node.misconceptions = _clean_misconceptions(body.get("misconceptions") or [])
    node.prerequisite_codes = _clean_codes(body.get("prerequisite_codes") or [])
    node.encompasses_codes = _clean_codes(body.get("encompasses_codes") or [])
    node.marked_complete = False
    node.updated_at = _now()
    _sync_edges(db, node)
    _unready(db, node.id)
    db.flush()
    return node

def _first_sentence(text: str) -> str:
    cleaned = (text or "").strip()
    if not cleaned:
        return ""
    return re.split(r"(?<=[.])\s+", cleaned, maxsplit=1)[0].strip()




def _structure_row(node: KcNode, codes: set[str], position: int) -> dict:
    return {
        "id": str(node.id),
        "code": node.code,
        "title": node.title,
        "description": node.description or "",
        "standards": [str(code) for code in (node.standards or []) if str(code).strip()],
        "summary": (node.description or node.title or "").strip(),
        "position": position,
        "missing": gaps_for(node, codes),
        "marked_complete": bool(node.marked_complete),
    }

def structure(db: Session, goal: KcGoal) -> dict:
    """Pushed components grouped by the blueprint unit that owns them."""
    targets = load_targets(db, goal)
    codes = set(_nodes_by_code(db))
    by_code = {node.code: node for node in targets}
    blueprint = goal.blueprint if isinstance(goal.blueprint, dict) else {}
    groups: list[dict] = []
    used: set[str] = set()
    position = 0
    for index, unit in enumerate(blueprint.get("units") or []):
        if not isinstance(unit, dict):
            continue
        rows = []
        for item in unit.get("components") or []:
            if not isinstance(item, dict):
                continue
            node = by_code.get(str(item.get("code") or ""))
            if node is None or str(node.id) in used:
                continue
            position += 1
            used.add(str(node.id))
            rows.append(_structure_row(node, codes, position))
        if rows:
            groups.append(
                {
                    "title": str(unit.get("title") or f"Unit {index + 1}"),
                    "unit_index": index,
                    "components": rows,
                }
            )
    extras = []
    for node in targets:
        if str(node.id) in used:
            continue
        position += 1
        extras.append(_structure_row(node, codes, position))
    if extras:
        groups.append({"title": "Components", "unit_index": None, "components": extras})
    return {"course_id": str(goal.id), "groups": groups}


def clear_course_components(db: Session, goal: KcGoal, codes: set[str] | None = None) -> None:
    """Drop this course's components. Unshared nodes are deleted. Shared nodes stay on their other course.

    codes limits the drop to those component codes. None clears every target on the course.
    """
    targets = load_targets(db, goal)
    chosen = [node for node in targets if codes is None or node.code in codes]
    extras = load_patches(db, targets) if codes is None else []
    keep = _ids_on_other_courses(db, goal.id)
    chosen_ids = {str(node.id) for node in chosen}
    if codes is None:
        goal.target_kc_ids = []
    else:
        goal.target_kc_ids = [item for item in _target_ids(goal) if item not in chosen_ids]
    for node in [*chosen, *extras]:
        if node.id in keep:
            continue
        delete_node(db, node)
    if codes is None:
        goal.target_kc_ids = []
    goal.ready = False
    goal.updated_at = _now()


def network(db: Session, goal: KcGoal) -> dict:
    targets = load_targets(db, goal)
    patches = load_patches(db, targets)
    shown = targets + patches
    target_ids = {node.id for node in targets}
    ids = [node.id for node in shown]
    edges = []
    if ids:
        for edge in db.scalars(select(KcEdge).where(KcEdge.from_kc.in_(ids), KcEdge.to_kc.in_(ids))):
            source = db.get(KcNode, edge.from_kc)
            dest = db.get(KcNode, edge.to_kc)
            if source is None or dest is None:
                continue
            edges.append({"from_code": source.code, "to_code": dest.code, "kind": edge.kind})
    return {
        "nodes": [
            _summary(node, target=node.id in target_ids) | {"patch": node.id not in target_ids}
            for node in shown
        ],
        "edges": edges,
    }


def mark_ready(db: Session, goal: KcGoal) -> KcGoal:
    problems = readiness_problems(db, goal)
    if problems:
        raise HTTPException(status_code=422, detail=problems)
    goal.ready = True
    goal.updated_at = _now()
    if goal.published_at is None:
        goal.published_at = goal.updated_at
    db.flush()
    return goal


def disable_course(db: Session, goal: KcGoal) -> KcGoal:
    """Take a ready course off the child list and the parent library. Lessons and chats stay."""
    goal.ready = False
    goal.updated_at = _now()
    db.flush()
    return goal


def _iso(moment: datetime | None) -> str | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.isoformat()


def _student_misconceptions_for(
    state: KcState | None, sessions: list[KcSession]
) -> list[str]:
    found: list[str] = []
    if state is not None and isinstance(state.result, dict):
        raw_list = state.result.get("misconceptions")
        if isinstance(raw_list, list):
            for item in raw_list:
                text = str(item or "").strip()
                if text and text not in found:
                    found.append(text)
        single = str(state.result.get("misconception") or "").strip()
        if single and single not in found:
            found.append(single)
    for row in sessions:
        last = str(row.last_misconception or "").strip()
        if last and last not in found:
            found.append(last)
    return found


def _synthesize_course_insights(
    units: list[dict],
) -> tuple[list[dict], list[dict]]:
    accomplishments: list[dict] = []
    opportunities: list[dict] = []
    unit_by_code = {u["code"]: u for u in units}

    for u in units:
        if u.get("patch"):
            continue
        cid = str(u["id"])
        ccode = str(u["code"])
        ctitle = str(u["title"])
        mastery = str(u.get("mastery") or "")
        status = str(u.get("status") or "not_started")
        strong = str(u.get("what_was_strong") or "").strip()
        work_on = str(u.get("what_to_work_on") or "").strip()
        core_truth = str(u.get("core_truth") or "").strip()
        b_details = u.get("block_details") or []

        # Accomplishments
        if strong and strong not in {"The finished blocks held.", "A required block was revealed.", "None stored."}:
            accomplishments.append(
                {
                    "component_id": cid,
                    "component_code": ccode,
                    "component_title": ctitle,
                    "kind": "strength",
                    "summary": strong,
                    "detail": core_truth or None,
                }
            )
        if mastery == "known" and int(u.get("revealed_blocks_count") or 0) == 0:
            first_try_cnt = int(u.get("first_try_blocks_count") or 0)
            total_b = int(u.get("total_outcomes") or u.get("total_blocks") or 0)
            accomplishments.append(
                {
                    "component_id": cid,
                    "component_code": ccode,
                    "component_title": ctitle,
                    "kind": "mastered",
                    "summary": f"Mastered {ctitle} with zero help ({first_try_cnt}/{total_b} outcomes shown without help).",
                    "detail": core_truth or None,
                }
            )
        if int(u.get("first_try_blocks_count") or 0) >= 2:
            accomplishments.append(
                {
                    "component_id": cid,
                    "component_code": ccode,
                    "component_title": ctitle,
                    "kind": "first_try_streak",
                    "summary": f"{u['first_try_blocks_count']} blocks passed on the first try in {ctitle}.",
                    "detail": None,
                }
            )

        # Opportunities
        if work_on and work_on not in {"Use this on the next piece.", "None stored."}:
            opportunities.append(
                {
                    "component_id": cid,
                    "component_code": ccode,
                    "component_title": ctitle,
                    "kind": "weakness",
                    "summary": work_on,
                    "detail": str(u.get("score_justification") or "") or None,
                }
            )
        for blk in b_details:
            if blk.get("revealed"):
                opportunities.append(
                    {
                        "component_id": cid,
                        "component_code": ccode,
                        "component_title": ctitle,
                        "kind": "revealed_block",
                        "summary": f"Block {blk['index']} ({blk['label']}) was revealed after {blk['attempts']} attempts.",
                        "detail": blk.get("rubric_line") or blk.get("prompt_preview") or None,
                    }
                )
            elif blk.get("outcome") == "passed" and int(blk.get("attempts") or 0) >= 2:
                opportunities.append(
                    {
                        "component_id": cid,
                        "component_code": ccode,
                        "component_title": ctitle,
                        "kind": "revealed_block",
                        "summary": f"Block {blk['index']} ({blk['label']}) needed {blk['attempts']} attempts before passing.",
                        "detail": blk.get("rubric_line") or blk.get("prompt_preview") or None,
                    }
                )
        for misc in u.get("student_misconceptions") or []:
            opportunities.append(
                {
                    "component_id": cid,
                    "component_code": ccode,
                    "component_title": ctitle,
                    "kind": "misconception",
                    "summary": f"Captured misconception on {ctitle}: {misc}",
                    "detail": core_truth or None,
                }
            )
        for pcode in u.get("prerequisite_codes") or []:
            punit = unit_by_code.get(pcode)
            if punit and (punit.get("mastery") == "fragile" or punit.get("status") != "completed"):
                if punit.get("mastery") == "fragile":
                    opportunities.append(
                        {
                            "component_id": str(punit["id"]),
                            "component_code": str(punit["code"]),
                            "component_title": str(punit["title"]),
                            "kind": "fragile_prerequisite",
                            "summary": f"Prerequisite {punit['title']} is fragile and supports {ctitle}.",
                            "detail": str(punit.get("core_truth") or "") or None,
                        }
                    )
        if status == "in_progress":
            done_b = int(u.get("shown_outcomes") or u.get("finished_blocks") or 0)
            tot_b = int(u.get("total_outcomes") or u.get("total_blocks") or 0)
            opportunities.append(
                {
                    "component_id": cid,
                    "component_code": ccode,
                    "component_title": ctitle,
                    "kind": "in_progress",
                    "summary": f"{ctitle} is in progress ({done_b} of {tot_b} outcomes shown).",
                    "detail": str(u.get("outline") or u.get("description") or "") or None,
                }
            )

    return accomplishments, opportunities


def _course_shell(goal: KcGoal) -> dict:
    return {
        "id": str(goal.id),
        "code": goal.code,
        "title": goal.title,
        "description": goal.description or "",
        "audience": goal.audience,
        "kind": goal.kind,
        "minutes": goal.minutes if goal.kind == "time_boxed" else None,
    }


def _card_labels(db: Session, goal: KcGoal) -> dict:
    """New is the first two weeks after publish. Made by is the parent, when they left it on."""
    made_by = ""
    if goal.created_by_parent_id is not None:
        drafting = goal.drafting if isinstance(goal.drafting, dict) else {}
        shell = drafting.get("parent_shell") if isinstance(drafting.get("parent_shell"), dict) else {}
        if shell.get("show_maker") is not False:
            from app.models import Parent

            parent = db.get(Parent, goal.created_by_parent_id)
            made_by = " ".join(parent.name.split()) if parent is not None else ""
    is_new = False
    if goal.published_at is not None:
        moment = goal.published_at
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        is_new = datetime.now(timezone.utc) - moment <= timedelta(days=14)
    return {"made_by": made_by, "is_new": is_new}


def _empty_course_card(goal: KcGoal, targets: list[KcNode]) -> dict:
    total_outcomes = 0
    for node in targets:
        spec = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
        outcomes = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else []
        total_outcomes += len(outcomes)
    card = _course_shell(goal)
    card.update(
        {
            "component_count": len(targets),
            "completed_count": 0,
            "known_count": 0,
            "fragile_count": 0,
            "in_progress_count": 0,
            "not_started_count": len(targets),
            "percent": 0,
            "known_percent": 0,
            "prerequisite_codes": [],
            "unlocked": True,
            "total_outcomes_count": total_outcomes,
            "shown_outcomes_count": 0,
            "depth_rungs_count": 0,
            "first_try_pass_count": 0,
            "last_active_at": None,
            "accomplishments_preview": [],
            "opportunities_preview": [],
            **empty_stars(),
            "course_complete": False,
            "started": False,
            "current_topic": None,
            "tutor": None,
            "warmup_count": 0,
            "placement_eligible": False,
            "placement_status": "not_started",
            "placement_max_probes": 0,
        }
    )
    return card


@dataclass
class _CourseCardLoad:
    goals: list[KcGoal]
    targets: dict[uuid.UUID, list[KcNode]]
    patches: dict[uuid.UUID, list[KcNode]]
    nodes_by_code: dict[str, KcNode]
    states: dict[uuid.UUID, dict[uuid.UUID, KcState]]
    sessions_by_node: dict[tuple[uuid.UUID, uuid.UUID], dict[uuid.UUID, list[KcSession]]]
    sessions_by_goal: dict[tuple[uuid.UUID, uuid.UUID], list[KcSession]]
    profiles_by_id: dict[str, TutorProfile]
    profiles_by_slug: dict[str, TutorProfile]
    default_profile: TutorProfile
    course_states: dict[tuple[uuid.UUID, uuid.UUID], object] = None  # type: ignore[assignment]


def _nodes_by_ids(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, KcNode]:
    unique = list(dict.fromkeys(ids))
    if not unique:
        return {}
    return {node.id: node for node in db.scalars(select(KcNode).where(KcNode.id.in_(unique)))}


def _nulls_first_desc(moment: datetime | None) -> datetime:
    """Match PostgreSQL ORDER BY column DESC, which sorts nulls first."""
    if moment is None:
        return datetime.max.replace(tzinfo=timezone.utc)
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment


def _session_sort_key(row: KcSession) -> tuple[datetime, datetime]:
    return (_nulls_first_desc(row.updated_at), _nulls_first_desc(row.created_at))


def _cached_profile(load: _CourseCardLoad, profile_id: object) -> TutorProfile | None:
    if profile_id is None:
        return None
    key = str(profile_id).strip()
    if not key:
        return None
    found = load.profiles_by_id.get(key) or load.profiles_by_slug.get(key)
    if found is not None:
        return found
    if key == "1":
        for row in load.profiles_by_id.values():
            if row.is_default:
                return row
        return load.profiles_by_id.get(PROFILE_ID)
    return None


def _resolve_cached_profile(
    load: _CourseCardLoad,
    student: Student,
    profile_id: object = None,
) -> TutorProfile:
    if profile_id is not None and str(profile_id).strip():
        found = _cached_profile(load, profile_id)
        if found is not None:
            return found
    preferred = getattr(student, "preferred_tutor_profile_id", None)
    if preferred:
        found = _cached_profile(load, preferred)
        if found is not None:
            return found
    return load.default_profile


def _card_tutor(load: _CourseCardLoad, student: Student, goal_id: uuid.UUID) -> dict:
    rows = [row for row in load.sessions_by_goal.get((student.id, goal_id), []) if row.tutor_profile_id]
    rows.sort(key=_session_sort_key, reverse=True)
    bound = str(rows[0].tutor_profile_id) if rows else ""
    if bound:
        profile = _resolve_cached_profile(load, student, bound)
        source = "course"
    else:
        profile = _resolve_cached_profile(load, student)
        source = "preferred" if getattr(student, "preferred_tutor_profile_id", None) else "default"
    return {**_tutor_public(profile), "source": source}


def _load_course_cards(db: Session, students: list[Student]) -> _CourseCardLoad:
    """Ready courses, their topics, and this roster's state, in a few queries."""
    goals = list(db.scalars(select(KcGoal).where(KcGoal.ready.is_(True)).order_by(KcGoal.title)))
    profiles = list(db.scalars(select(TutorProfile)))
    profiles_by_id = {row.id: row for row in profiles}
    profiles_by_slug = {row.slug: row for row in profiles if row.slug}
    default_profile = profiles_by_id.get(PROFILE_ID) or load_profile(db)
    empty = _CourseCardLoad(
        goals=[],
        targets={},
        patches={},
        nodes_by_code={},
        states={},
        sessions_by_node={},
        sessions_by_goal={},
        profiles_by_id=profiles_by_id,
        profiles_by_slug=profiles_by_slug,
        default_profile=default_profile,
        course_states={},
    )
    if not goals:
        return empty
    target_ids: list[uuid.UUID] = []
    targets: dict[uuid.UUID, list[KcNode]] = {}
    nodes_by_id = _nodes_by_ids(
        db,
        [_uuid(item) for goal in goals for item in _target_ids(goal)],
    )
    for goal in goals:
        ordered: list[KcNode] = []
        for item in _target_ids(goal):
            node = nodes_by_id.get(_uuid(item))
            if node is not None:
                ordered.append(node)
                target_ids.append(node.id)
        targets[goal.id] = ordered
    codes: list[str] = []
    seen_codes: set[str] = set()
    for ordered in targets.values():
        for code in _referenced_codes(ordered):
            if code not in seen_codes:
                seen_codes.add(code)
                codes.append(code)
    if codes:
        for node in db.scalars(select(KcNode).where(KcNode.code.in_(codes))):
            nodes_by_id.setdefault(node.id, node)
    unique_targets = list(dict.fromkeys(target_ids))
    edges: list[KcEdge] = []
    if unique_targets:
        edges = list(
            db.scalars(
                select(KcEdge).where(
                    or_(KcEdge.from_kc.in_(unique_targets), KcEdge.to_kc.in_(unique_targets))
                )
            )
        )
        missing = [
            node_id
            for edge in edges
            for node_id in (edge.from_kc, edge.to_kc)
            if node_id not in nodes_by_id
        ]
        nodes_by_id.update(_nodes_by_ids(db, missing))
    nodes_by_code = {node.code: node for node in nodes_by_id.values()}
    patches: dict[uuid.UUID, list[KcNode]] = {}
    for goal in goals:
        goal_targets = targets.get(goal.id, [])
        target_set = {node.id for node in goal_targets}
        found: list[KcNode] = []
        seen: set[uuid.UUID] = set()
        for code in _referenced_codes(goal_targets):
            node = nodes_by_code.get(code)
            if node is None or node.id in target_set or node.id in seen:
                continue
            seen.add(node.id)
            found.append(node)
        edge_ids: list[uuid.UUID] = []
        seen_edge: set[uuid.UUID] = set()
        for edge in edges:
            if edge.from_kc not in target_set and edge.to_kc not in target_set:
                continue
            for node_id in (edge.from_kc, edge.to_kc):
                if node_id not in seen_edge:
                    seen_edge.add(node_id)
                    edge_ids.append(node_id)
        for node_id in edge_ids:
            if node_id in target_set or node_id in seen:
                continue
            node = nodes_by_id.get(node_id)
            if node is None:
                continue
            seen.add(node.id)
            found.append(node)
        patches[goal.id] = found
    student_ids = list(dict.fromkeys(student.id for student in students))
    node_ids = list(nodes_by_id)
    states: dict[uuid.UUID, dict[uuid.UUID, KcState]] = {}
    if student_ids and node_ids:
        for row in db.scalars(
            select(KcState).where(KcState.student_id.in_(student_ids), KcState.kc_id.in_(node_ids))
        ):
            states.setdefault(row.student_id, {})[row.kc_id] = row
    sessions_by_node: dict[tuple[uuid.UUID, uuid.UUID], dict[uuid.UUID, list[KcSession]]] = {}
    sessions_by_goal: dict[tuple[uuid.UUID, uuid.UUID], list[KcSession]] = {}
    goal_ids = [goal.id for goal in goals]
    if student_ids and goal_ids:
        run_ids = _latest_run_map(db, student_ids, goal_ids)
        for row in db.scalars(
            select(KcSession).where(KcSession.student_id.in_(student_ids), KcSession.goal_id.in_(goal_ids))
        ):
            key = (row.student_id, row.goal_id)
            if not _on_current_run(row, run_ids.get(key)):
                continue
            sessions_by_goal.setdefault(key, []).append(row)
            sessions_by_node.setdefault(key, {}).setdefault(row.kc_id, []).append(row)
    course_states: dict[tuple[uuid.UUID, uuid.UUID], object] = {}
    if student_ids and goal_ids:
        from app.models import LearnerCourseState

        for row in db.scalars(
            select(LearnerCourseState).where(
                LearnerCourseState.student_id.in_(student_ids),
                LearnerCourseState.goal_id.in_(goal_ids),
            )
        ):
            course_states[(row.student_id, row.goal_id)] = row
    empty.goals = goals
    empty.targets = targets
    empty.patches = patches
    empty.nodes_by_code = nodes_by_code
    empty.states = states
    empty.sessions_by_node = sessions_by_node
    empty.sessions_by_goal = sessions_by_goal
    empty.course_states = course_states
    return empty


def _prerequisites_ready(
    node: KcNode,
    course_by_code: dict[str, KcNode],
    nodes_by_code: dict[str, KcNode],
    states: dict[uuid.UUID, KcState],
) -> bool:
    for code in _clean_codes(node.prerequisite_codes):
        other = course_by_code.get(code) or nodes_by_code.get(code)
        if other is None or not _is_settled(states, other):
            return False
    return True


def _filled_justification(
    stored: str,
    *,
    mastery: str,
    status: str,
    passed_b: int,
    revealed_b: int,
    done: int,
    total: int,
) -> str:
    if stored:
        return stored
    if mastery == "known":
        if passed_b > 0:
            return f"Known — all {passed_b} outcome(s) shown without help."
        return "Known — every outcome in this lesson was shown."
    if mastery == "fragile":
        if revealed_b > 0:
            return f"Fragile — {revealed_b} outcome(s) were shown with help."
        return "Fragile — an outcome was shown with help."
    if status == "in_progress":
        return f"In progress — {done} of {total} outcome(s) shown so far."
    return f"Not started — {total} outcome(s) in this lesson."


def _summary_unit(
    node: KcNode,
    *,
    patch: bool,
    goal: KcGoal,
    state: KcState | None,
    sessions: list[KcSession],
    cfg: dict,
    course_by_code: dict[str, KcNode],
    nodes_by_code: dict[str, KcNode],
    states: dict[uuid.UUID, KcState],
    everyone_codes: set[str],
) -> dict:
    status = _unit_status(state, node, sessions)
    mastery = _mastery_label(state, node, sessions, cfg)
    chosen = _count_session(node, sessions)
    touched = _iso(
        (chosen.updated_at if chosen is not None else None)
        or (state.last_practiced if state is not None else None)
    )
    if patch:
        return {
            "id": str(node.id),
            "code": node.code,
            "title": node.title,
            "patch": True,
            "status": status,
            "mastery": mastery,
            "core_truth": node.core_truth or "",
            "updated_at": touched,
        }
    from app.item_loop import goals_depth_progress

    depth = goals_depth_progress(chosen, node)
    done, total = depth["shown_outcomes"], depth["total_outcomes"]
    first_try_b, revealed_b = depth["first_try_outcomes"], depth["helped_outcomes"]
    details = []
    passed_b = first_try_b
    result = state.result if state is not None and isinstance(state.result, dict) else {}
    stored_just = str(result.get("justification") or "").strip()
    locked = status == "not_started" and not _prerequisites_ready(node, course_by_code, nodes_by_code, states)
    return {
        "id": str(node.id),
        "code": node.code,
        "title": node.title,
        "description": node.description or "",
        "outline": node.outline or "",
        "core_truth": node.core_truth or "",
        "patch": False,
        "status": status,
        "mastery": mastery,
        "child_status": child_status_label(status, mastery, locked=locked),
        "shown_outcomes": done,
        "total_outcomes": total,
        "finished_blocks": done,
        "total_blocks": total,
        "depth_rungs": depth["depth_rungs"],
        "depth_rungs_total": depth["depth_rungs_total"],
        "first_try_outcomes_count": first_try_b,
        "helped_outcomes_count": revealed_b,
        "first_try_blocks_count": first_try_b,
        "revealed_blocks_count": revealed_b,
        "what_was_strong": str(result.get("strong") or "").strip(),
        "what_to_work_on": str(result.get("work_on") or "").strip(),
        "score_justification": _filled_justification(
            stored_just,
            mastery=mastery,
            status=status,
            passed_b=passed_b,
            revealed_b=revealed_b,
            done=done,
            total=total,
        ),
        "student_misconceptions": _student_misconceptions_for(state, sessions),
        "prerequisite_codes": [code for code in _clean_codes(node.prerequisite_codes) if code in everyone_codes],
        "block_details": details,
        "updated_at": touched,
    }


def _course_card(
    load: _CourseCardLoad,
    student: Student,
    goal: KcGoal,
    states: dict[uuid.UUID, KcState],
    cfg: dict,
) -> dict:
    targets = load.targets.get(goal.id, [])
    patches = load.patches.get(goal.id, [])
    everyone = targets + patches
    course_by_code = {node.code: node for node in everyone}
    everyone_codes = set(course_by_code)
    node_sessions = load.sessions_by_node.get((student.id, goal.id), {})
    shared = {
        "goal": goal,
        "cfg": cfg,
        "course_by_code": course_by_code,
        "nodes_by_code": load.nodes_by_code,
        "states": states,
        "everyone_codes": everyone_codes,
    }
    units = [
        _summary_unit(
            node,
            patch=False,
            state=states.get(node.id),
            sessions=node_sessions.get(node.id, []),
            **shared,
        )
        for node in targets
    ]
    target_ids = {node.id for node in targets}
    units.extend(
        _summary_unit(
            node,
            patch=True,
            state=states.get(node.id),
            sessions=node_sessions.get(node.id, []),
            **shared,
        )
        for node in patches
        if node.id not in target_ids
    )
    target_units = [unit for unit in units if not unit.get("patch")]
    known = sum(1 for node in targets if _is_known(states, node))
    conceptual_known = sum(1 for node in targets if node.kc_type == "conceptual" and _is_known(states, node))
    fastest = next(
        (
            node
            for node in targets
            if not _is_settled(states, node)
            and _prerequisites_ready(node, course_by_code, load.nodes_by_code, states)
            and not (node.kc_type == "synthesis" and conceptual_known < SYNTHESIS_CONCEPTUAL_MIN)
        ),
        None,
    )
    cards = [{"role": "fastest", "id": str(fastest.id)}] if fastest is not None else []
    completed = sum(1 for unit in target_units if unit.get("status") == "completed")
    in_progress = sum(1 for unit in target_units if unit.get("status") == "in_progress")
    accomplishments, opportunities = _synthesize_course_insights(units)
    star_roll = stars_from_units(units)
    external: list[str] = []
    for node in targets:
        for code in _clean_codes(node.prerequisite_codes):
            if code not in everyone_codes and code not in external:
                external.append(code)
    timestamps = [
        unit["updated_at"]
        for unit in units
        if isinstance(unit.get("updated_at"), str) and unit["updated_at"]
    ]
    started_flag = completed + in_progress > 0
    from app.kc_placement import (
        PLACEMENT_MIN_COMPONENTS,
        course_warmups,
        max_probes_for_course,
    )

    cstate = (load.course_states or {}).get((student.id, goal.id))
    p_status = str(getattr(cstate, "placement_status", "not_started") or "not_started")
    p_eligible = (
        bool(goal.ready)
        and not bool(getattr(student, "is_test", False))
        and len(targets) >= PLACEMENT_MIN_COMPONENTS
        and not started_flag
        and p_status in {"not_started", "in_progress"}
    )
    warmups_due = course_warmups(targets, states)
    card = _course_shell(goal)
    card.update(
        {
            "component_count": len(target_units),
            "completed_count": completed,
            "known_count": sum(
                1 for unit in target_units if unit.get("status") == "completed" and unit.get("mastery") == "known"
            ),
            "fragile_count": sum(
                1 for unit in target_units if unit.get("status") == "completed" and unit.get("mastery") == "fragile"
            ),
            "in_progress_count": in_progress,
            "not_started_count": sum(1 for unit in target_units if unit.get("status") == "not_started"),
            "percent": _percent(completed, len(target_units)),
            "known_percent": _percent(known, len(targets)),
            "prerequisite_codes": external,
            "unlocked": True,
            "total_outcomes_count": sum(int(unit.get("total_outcomes") or unit.get("total_blocks") or 0) for unit in target_units),
            "shown_outcomes_count": sum(int(unit.get("shown_outcomes") or unit.get("finished_blocks") or 0) for unit in target_units),
            "depth_rungs_count": sum(int(unit.get("depth_rungs") or 0) for unit in target_units),
            "first_try_pass_count": sum(int(unit.get("first_try_blocks_count") or 0) for unit in target_units),
            "last_active_at": max(timestamps) if timestamps else None,
            "accomplishments_preview": accomplishments[:3],
            "opportunities_preview": opportunities[:3],
            **star_roll,
            "course_complete": bool(targets) and all(_is_settled(states, node) for node in targets),
            "started": started_flag,
            "current_topic": _current_topic({"units": units, "cards": cards}),
            "tutor": _card_tutor(load, student, goal.id),
            "warmup_count": len(warmups_due),
            "placement_eligible": p_eligible,
            "placement_status": p_status,
            "placement_max_probes": max_probes_for_course(len(targets)),
        }
    )
    return card


def _ready_course_cards(db: Session, students: list[Student]) -> dict[uuid.UUID, list[dict]]:
    """Started, complete, and stars for every ready course, plus the child-home card fields."""
    if not students:
        return {}
    load = _load_course_cards(db, students)
    configs: dict[uuid.UUID, dict] = {}
    cards: dict[uuid.UUID, list[dict]] = {}
    for student in students:
        cfg = configs.get(student.id)
        if cfg is None:
            cfg = effective_kc_tutor_config(_resolve_cached_profile(load, student))
            configs[student.id] = cfg
        states = load.states.get(student.id, {})
        cards[student.id] = [
            _course_card(load, student, goal, states, cfg) | _card_labels(db, goal) for goal in load.goals
        ]
    return cards


def tutor_courses(db: Session, *, student_id: uuid.UUID | None = None) -> list[dict]:
    """Ready-course cards. The same counts and stars as progress(), without that payload."""
    student = db.get(Student, student_id) if student_id is not None else None
    if student is None:
        student = db.scalar(select(Student).where(Student.is_test.is_(False)).order_by(Student.created_at))
    if student is not None:
        return _ready_course_cards(db, [student]).get(student.id, [])
    goals = list(db.scalars(select(KcGoal).where(KcGoal.ready.is_(True)).order_by(KcGoal.title)))
    return [_empty_course_card(goal, load_targets(db, goal)) | _card_labels(db, goal) for goal in goals]


def _tutor_public(profile) -> dict:
    return {
        "id": str(profile.id),
        "name": str(getattr(profile, "name", None) or "Default"),
        "description": str(getattr(profile, "description", None) or ""),
        "avatar_preset": str(getattr(profile, "avatar_preset", None) or "default_circle"),
        "avatar_url": getattr(profile, "avatar_url", None),
        "is_default": bool(getattr(profile, "is_default", False)),
    }


def _course_tutor_id(db: Session, student_id: uuid.UUID, goal_id: uuid.UUID) -> str | None:
    """Tutor last stored on a session for this child and course."""
    row = db.scalar(
        select(KcSession)
        .where(
            KcSession.student_id == student_id,
            KcSession.goal_id == goal_id,
            KcSession.tutor_profile_id.is_not(None),
        )
        .order_by(KcSession.updated_at.desc(), KcSession.created_at.desc())
    )
    if row is None or not row.tutor_profile_id:
        return None
    return str(row.tutor_profile_id)


def course_tutor_choice(db: Session, student: Student, goal_id: uuid.UUID) -> dict:
    """Course binding wins. Otherwise the child's preferred tutor is the pre-selection."""
    bound = _course_tutor_id(db, student.id, goal_id)
    if bound:
        profile = resolve_active_profile(db, student=student, profile_id=bound)
        source = "course"
    else:
        profile = resolve_active_profile(db, student=student)
        source = "preferred" if getattr(student, "preferred_tutor_profile_id", None) else "default"
    return {**_tutor_public(profile), "source": source}


def _topic_snapshot(unit: dict | None) -> dict | None:
    if not unit:
        return None
    return {
        "id": unit["id"],
        "code": unit["code"],
        "title": unit["title"],
        "status": unit["status"],
        "child_status": unit.get("child_status") or "Up Next",
        "shown_outcomes": int(unit.get("shown_outcomes") or unit.get("finished_blocks") or 0),
        "total_outcomes": int(unit.get("total_outcomes") or unit.get("total_blocks") or 0),
        "depth_rungs": int(unit.get("depth_rungs") or 0),
    }


def _first_unfinished_unit(units: list[dict]) -> dict | None:
    """Next unfinished topic in course order. A later jump does not skip earlier work."""
    return next((unit for unit in units if unit.get("status") != "completed"), None)


def _current_topic(prog: dict) -> dict | None:
    units = [unit for unit in prog.get("units") or [] if not unit.get("patch")]
    return _topic_snapshot(_first_unfinished_unit(units))


def bind_course_tutor(
    db: Session,
    student: Student,
    goal: KcGoal,
    tutor_profile_id: str | int | None,
    *,
    update_preferred: bool = True,
):
    """Remember a tutor on this course's sessions. Other courses keep their own tutor."""
    if tutor_profile_id is None or not str(tutor_profile_id).strip():
        raise HTTPException(status_code=422, detail="Choose a tutor.")
    profile = get_profile_by_id_or_slug(db, tutor_profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Tutor profile not found")
    rows = list(
        db.scalars(
            select(KcSession).where(
                KcSession.student_id == student.id,
                KcSession.goal_id == goal.id,
            )
        )
    )
    for row in rows:
        row.tutor_profile_id = profile.id
    if update_preferred:
        student.preferred_tutor_profile_id = profile.id
    db.flush()
    return profile


def _start_component(db: Session, student: Student, goal: KcGoal, kc_id: uuid.UUID | None) -> KcNode:
    if kc_id is not None:
        node = db.get(KcNode, kc_id)
        if node is None:
            raise HTTPException(status_code=404, detail="That topic is not on this course.")
        return node
    prog = progress(db, goal, student)
    units = [unit for unit in prog.get("units") or [] if not unit.get("patch")]
    unfinished = _first_unfinished_unit(units)
    chosen_id = unfinished["id"] if unfinished is not None else None
    if chosen_id is None and units:
        chosen_id = units[0]["id"]
    if chosen_id is None:
        raise HTTPException(status_code=422, detail="This course has no topics yet.")
    node = db.get(KcNode, uuid.UUID(str(chosen_id)))
    if node is None:
        raise HTTPException(status_code=404, detail="That topic is not on this course.")
    return node


def start_course(
    db: Session,
    student: Student,
    goal: KcGoal,
    *,
    tutor_profile_id: str | int | None = None,
    kc_id: uuid.UUID | None = None,
) -> KcSession:
    """Open the course on its current topic and remember the tutor for this course only."""
    if not goal.ready:
        raise HTTPException(status_code=422, detail="This course is not ready.")
    explicit = tutor_profile_id is not None and str(tutor_profile_id).strip()
    if explicit:
        profile = get_profile_by_id_or_slug(db, tutor_profile_id)
        if profile is None:
            raise HTTPException(status_code=404, detail="Tutor profile not found")
        update_preferred = True
    else:
        bound = _course_tutor_id(db, student.id, goal.id)
        profile = resolve_active_profile(db, student=student, profile_id=bound)
        update_preferred = False
    node = _start_component(db, student, goal, kc_id)
    session = open_session(db, student, goal, node, tutor_profile_id=profile.id)
    bind_course_tutor(db, student, goal, profile.id, update_preferred=update_preferred)
    return session


def learner_roster(db: Session) -> list[dict]:
    """Chooser cards: each real child, courses in progress, and stars across ready courses."""
    students = [row for row in db.scalars(select(Student)) if not row.is_test]
    students.sort(key=lambda student: (student.display_name or "").lower())
    cards = _ready_course_cards(db, students)
    roster: list[dict] = []
    for student in students:
        courses = cards.get(student.id, [])
        in_progress = sum(1 for course in courses if course.get("started") and not course.get("course_complete"))
        stars = sum(int(course.get("stars") or 0) for course in courses)
        roster.append(
            {
                "student": student_out(student).model_dump(mode="json"),
                "in_progress_course_count": in_progress,
                "stars": stars,
                **explorer_progress(stars),
            }
        )
    return roster


def _state_map(db: Session, student_id: uuid.UUID, node_ids: list[uuid.UUID]) -> dict[uuid.UUID, KcState]:
    if not node_ids:
        return {}
    rows = db.scalars(
        select(KcState).where(KcState.student_id == student_id, KcState.kc_id.in_(node_ids))
    )
    return {row.kc_id: row for row in rows}


def _is_known(states: dict[uuid.UUID, KcState], node: KcNode) -> bool:
    row = states.get(node.id)
    return row is not None and row.status == "known"


def _is_settled(states: dict[uuid.UUID, KcState], node: KcNode) -> bool:
    """Known, fragile, or an unassessed finish. An open walk does not unlock the next topic."""
    row = states.get(node.id)
    if row is None:
        return False
    if row.status in {"known", "fragile"}:
        return True
    result = row.result if isinstance(row.result, dict) else {}
    return str(result.get("verdict") or "") == "unassessed"


def _ring_status(states: dict[uuid.UUID, KcState], node: KcNode) -> str:
    row = states.get(node.id)
    if row is None or row.status == "unknown":
        return "not_started"
    return row.status


def _percent(known: int, total: int) -> int:
    if total <= 0:
        return 0
    return (known * 100 + total // 2) // total


def _next_ready_course(db: Session, goal: KcGoal) -> dict | None:
    ready = db.scalars(select(KcGoal).where(KcGoal.ready.is_(True)).order_by(KcGoal.title, KcGoal.code))
    seen = False
    for item in ready:
        if seen and item.id != goal.id:
            return {"id": str(item.id), "code": item.code, "title": item.title}
        if item.id == goal.id:
            seen = True
    return None


def _latest_run_map(
    db: Session, student_ids: list[uuid.UUID], goal_ids: list[uuid.UUID]
) -> dict[tuple[uuid.UUID, uuid.UUID], uuid.UUID]:
    if not student_ids or not goal_ids:
        return {}
    latest: dict[tuple[uuid.UUID, uuid.UUID], tuple[datetime, uuid.UUID]] = {}
    rows = db.scalars(
        select(KcCourseRun).where(
            KcCourseRun.student_id.in_(student_ids),
            KcCourseRun.goal_id.in_(goal_ids),
        )
    )
    for row in rows:
        key = (row.student_id, row.goal_id)
        stamp = row.created_at or _now()
        current = latest.get(key)
        if current is None or stamp >= current[0]:
            latest[key] = (stamp, row.id)
    return {key: value[1] for key, value in latest.items()}


def _on_current_run(session: KcSession, run_id: uuid.UUID | None) -> bool:
    """A session with no run still counts. A later run hides an older completion."""
    if run_id is None or session.course_run_id is None:
        return True
    return session.course_run_id == run_id


def _ensure_course_run(db: Session, student_id: uuid.UUID, goal_id: uuid.UUID) -> KcCourseRun:
    row = db.scalar(
        select(KcCourseRun)
        .where(KcCourseRun.student_id == student_id, KcCourseRun.goal_id == goal_id)
        .order_by(KcCourseRun.created_at.desc())
    )
    if row is not None:
        return row
    row = KcCourseRun(student_id=student_id, goal_id=goal_id)
    db.add(row)
    db.flush()
    return row


def _start_course_run(db: Session, student_id: uuid.UUID, goal_id: uuid.UUID) -> KcCourseRun:
    row = KcCourseRun(student_id=student_id, goal_id=goal_id)
    db.add(row)
    db.flush()
    return row


def _stamp_run_finished(db: Session, session: KcSession) -> None:
    """Mark this start finished once. A session with no run is left alone."""
    if session.course_run_id is None:
        return
    run = db.get(KcCourseRun, session.course_run_id)
    if run is None or run.completed_at is not None:
        return
    run.completed_at = _now()


def _sessions_for(
    db: Session, student_id: uuid.UUID, goal_id: uuid.UUID, node_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[KcSession]]:
    if not node_ids:
        return {}
    run_id = _latest_run_map(db, [student_id], [goal_id]).get((student_id, goal_id))
    grouped: dict[uuid.UUID, list[KcSession]] = {}
    rows = db.scalars(
        select(KcSession).where(
            KcSession.student_id == student_id,
            KcSession.goal_id == goal_id,
            KcSession.kc_id.in_(node_ids),
        )
    )
    for row in rows:
        if not _on_current_run(row, run_id):
            continue
        grouped.setdefault(row.kc_id, []).append(row)
    return grouped


def _run_graph2_sync_close(db: Session, session: KcSession, node: KcNode, blocks: list[dict]) -> dict:
    from app.graph2 import apply_sync_close
    from app.parent_copilot import record_parent_session_digest

    student = db.get(Student, session.student_id)
    if student is None:
        return {"end_card": None, "judge_pending": False}
    goal = db.get(KcGoal, session.goal_id) if session.goal_id else None
    out = apply_sync_close(
        db,
        session=session,
        student=student,
        goal=goal,
        node=node,
        blocks=blocks,
    )
    record_parent_session_digest(
        db,
        session=session,
        student=student,
        goal=goal,
        node=node,
    )
    return out



def _unit_status(state: KcState | None, node: KcNode, sessions: list[KcSession]) -> str:
    """Finished work is completed. In progress is only an open session."""
    del node
    if state is not None and state.status in {"known", "fragile"}:
        return "completed"
    if any(row.status == "completed" for row in sessions):
        return "completed"
    if any(row.status == "in_progress" for row in sessions):
        return "in_progress"
    return "not_started"


def _count_session(node: KcNode, sessions: list[KcSession]) -> KcSession | None:
    del node
    unfinished = [row for row in sessions if row.status == "in_progress"]
    chosen = unfinished or sessions
    if not chosen:
        return None
    return max(chosen, key=lambda row: row.updated_at or row.created_at or _now())

def _mastery_label(state: KcState | None, node: KcNode, sessions: list[KcSession], cfg: dict) -> str:
    del node, cfg
    if state is not None and state.status in {"known", "fragile"}:
        return state.status
    finished = [row for row in sessions if row.status == "completed"]
    if not finished:
        return ""
    assessed = [row for row in finished if str(row.verdict or "") in {"known", "fragile"}]
    if assessed:
        latest_assessed = max(assessed, key=lambda row: row.updated_at or row.created_at or _now())
        return str(latest_assessed.verdict or "")
    latest = max(finished, key=lambda row: row.updated_at or row.created_at or _now())
    return str(latest.verdict or "")

def _latest_redirect(db: Session, student_id: uuid.UUID, goal_id: uuid.UUID) -> KcNode | None:
    session = db.scalar(
        select(KcSession)
        .where(
            KcSession.student_id == student_id,
            KcSession.goal_id == goal_id,
            KcSession.redirect_kc_id.is_not(None),
        )
        .order_by(KcSession.updated_at.desc())
    )
    if session is None or session.redirect_kc_id is None:
        return None
    return db.get(KcNode, session.redirect_kc_id)


def _lesson_goals_for_parent(
    db: Session, student: Student, goal: KcGoal, node: KcNode, session: KcSession | None = None
) -> list[dict]:
    from app.item_memory import priority_overrides
    from app.item_spec import depth_label, depth_word, read_spec

    spec = read_spec(node.learning_spec if isinstance(node.learning_spec, dict) else {})
    overrides = priority_overrides(db, student, goal, node)
    held = session.item_state if session is not None and isinstance(session.item_state, dict) else {}
    state_goals = held.get("goals") if isinstance(held.get("goals"), dict) else {}
    rows = []
    for item in spec.get("outcomes") or []:
        if isinstance(item, dict):
            goal_id = str(item.get("id") or "")
            stored = state_goals.get(goal_id) if isinstance(state_goals.get(goal_id), dict) else {}
            shown = depth_word(stored.get("depth_shown") or stored.get("level_shown"))
            rows.append(
                {
                    "id": goal_id,
                    "text": str(item.get("text") or ""),
                    "priority": overrides.get(goal_id, str(item.get("priority") or "core")),
                    "status": str(stored.get("status") or "not_yet"),
                    "depth_shown": shown,
                    "depth_label": depth_label(shown) if shown else "Not yet",
                }
            )
    return rows


def _lesson_finish_depth(goal: KcGoal, node: KcNode) -> str:
    from app.item_spec import finish_depth_of, read_spec

    spec = read_spec(node.learning_spec if isinstance(node.learning_spec, dict) else {})
    return finish_depth_of(spec)


def _component_depth_for_parent(rows: list[dict]) -> tuple[str, str]:
    from app.item_spec import depth_label, depth_rank, depth_word

    core = [row for row in rows if str(row.get("priority") or "core") != "stretch"]
    if not core:
        return "", "Not yet"
    lowest = min(depth_rank(row.get("depth_shown")) for row in core)
    word = depth_word(lowest)
    return word, depth_label(lowest) if lowest else "Not yet"


def progress(db: Session, goal: KcGoal, student: Student) -> dict:
    if not goal.ready:
        raise HTTPException(status_code=422, detail="This course is not ready.")
    targets = load_targets(db, goal)
    patches = load_patches(db, targets)
    by_code = {node.code: node for node in targets + patches}
    everyone = targets + patches
    target_ids = {node.id for node in targets}
    states = _state_map(db, student.id, [node.id for node in everyone])
    sessions = _sessions_for(db, student.id, goal.id, [node.id for node in everyone])
    cfg = effective_kc_tutor_config(resolve_active_profile(db, student=student))
    known = sum(1 for node in targets if _is_known(states, node))
    conceptual_known = sum(
        1 for node in targets if node.kc_type == "conceptual" and _is_known(states, node)
    )

    def prerequisites_ready(node: KcNode) -> bool:
        for code in _clean_codes(node.prerequisite_codes):
            other = by_code.get(code) or _nodes_by_code(db).get(code)
            if other is None or not _is_settled(states, other):
                return False
        return True

    def offered(node: KcNode) -> bool:
        if _is_settled(states, node):
            return False
        if not prerequisites_ready(node):
            return False
        if node.kc_type == "synthesis" and conceptual_known < SYNTHESIS_CONCEPTUAL_MIN:
            return False
        return True

    available = [node for node in targets if offered(node)]
    fastest = available[0] if available else None
    redirect = _latest_redirect(db, student.id, goal.id)
    patch = None
    if redirect is not None and not _is_known(states, redirect):
        patch = redirect
    else:
        for node in targets:
            if _is_known(states, node):
                continue
            for code in _clean_codes(node.prerequisite_codes):
                other = by_code.get(code)
                if other is None or other.id in {item.id for item in targets}:
                    continue
                if not _is_known(states, other):
                    patch = other
                    break
            if patch is not None:
                break
    stretch = None
    if fastest is not None:
        synthesis = next(
            (node for node in available if node.kc_type == "synthesis" and node.id != fastest.id),
            None,
        )
        if synthesis is not None:
            stretch = synthesis
        else:
            later = [node for node in available if node.id != fastest.id]
            stretch = later[-1] if later else None

    cards = []
    if fastest is not None:
        cards.append(
            {
                "role": "fastest",
                "label": CARD_LABELS["fastest"],
                "id": str(fastest.id),
                "code": fastest.code,
                "title": fastest.title,
                "kc_type": fastest.kc_type,
                "reason": "Prerequisites are finished, and this is the next component on the course.",
            }
        )
    if patch is not None and (fastest is None or patch.id != fastest.id):
        reason = "A foundation component that is not a target."
        if redirect is not None and patch.id == redirect.id:
            reason = "The last answer matched a misconception. This is the component that is actually broken."
        cards.append(
            {
                "role": "patch",
                "label": CARD_LABELS["patch"],
                "id": str(patch.id),
                "code": patch.code,
                "title": patch.title,
                "kc_type": patch.kc_type,
                "reason": reason,
            }
        )
    if stretch is not None:
        reason = "A later component whose prerequisites are finished."
        if stretch.kc_type == "synthesis":
            reason = (
                "A synthesis component. It waits until "
                f"{SYNTHESIS_CONCEPTUAL_MIN} conceptual components are known."
            )
        cards.append(
            {
                "role": "stretch",
                "label": CARD_LABELS["stretch"],
                "id": str(stretch.id),
                "code": stretch.code,
                "title": stretch.title,
                "kc_type": stretch.kc_type,
                "reason": reason,
            }
        )
    course_complete = bool(targets) and all(_is_settled(states, node) for node in targets)
    everyone_codes = {node.code for node in everyone}
    dependents_by_code: dict[str, list[str]] = {node.code: [] for node in everyone}
    for node in everyone:
        for pcode in _clean_codes(node.prerequisite_codes):
            if pcode in dependents_by_code and node.code not in dependents_by_code[pcode]:
                dependents_by_code[pcode].append(node.code)

    net_data = network(db, goal)

    def unit_row(node: KcNode) -> dict:
        node_sessions = sessions.get(node.id, [])
        state = states.get(node.id)
        chosen = _count_session(node, node_sessions)
        status = _unit_status(state, node, node_sessions)
        mastery = _mastery_label(state, node, node_sessions, cfg)
        from app.item_loop import goals_depth_progress

        depth = goals_depth_progress(chosen, node)
        done, total = depth["shown_outcomes"], depth["total_outcomes"]
        first_try_b, revealed_b = depth["first_try_outcomes"], depth["helped_outcomes"]
        b_details = []
        passed_b = first_try_b
        total_attempts = sum(int(b.get("attempts") or 0) for b in b_details)
        if chosen is not None and int(chosen.attempts or 0) > total_attempts:
            total_attempts = int(chosen.attempts or 0)

        res_dict = state.result if state is not None and isinstance(state.result, dict) else {}
        strong_val = str(res_dict.get("strong") or "").strip()
        work_on_val = str(res_dict.get("work_on") or "").strip()
        just_val = str(res_dict.get("justification") or "").strip()
        close_txt = str(res_dict.get("reply") or "").strip()

        if not just_val:
            if mastery == "known":
                just_val = (
                    f"Known — all {passed_b} outcome(s) shown without help."
                    if passed_b > 0
                    else "Known — every outcome in this lesson was shown."
                )
            elif mastery == "fragile":
                just_val = (
                    f"Fragile — {revealed_b} outcome(s) were shown with help."
                    if revealed_b > 0
                    else "Fragile — an outcome was shown with help."
                )
            elif status == "in_progress":
                just_val = f"In progress — {done} of {total} outcome(s) shown so far."
            else:
                just_val = f"Not started — {total} outcome(s) in this lesson."

        p_known_val = (
            round(max(float(state.stability or 0.0), 0.95), 2)
            if mastery == "known" and state is not None
            else (
                round(max(float(state.stability or 0.0), 0.45), 2)
                if mastery == "fragile" and state is not None
                else (0.25 if status == "in_progress" else 0.0)
            )
        )

        started_iso = _iso(chosen.created_at) if chosen is not None else None
        completed_iso = (
            _iso(chosen.updated_at if chosen is not None and chosen.status == "completed" else (state.last_practiced if state is not None and status == "completed" else None))
        )
        updated_iso = _iso(
            (chosen.updated_at if chosen is not None else None)
            or (state.last_practiced if state is not None else None)
        )
        prereqs_in_course = [c for c in _clean_codes(node.prerequisite_codes) if c in everyone_codes]
        locked = status == "not_started" and not prerequisites_ready(node)
        authored_misc = [
            {"wrong_move": str(m.get("wrong_move") or "").strip(), "broken_kc": str(m.get("broken_kc") or "").strip()}
            for m in (node.misconceptions or [])
            if isinstance(m, dict) and str(m.get("wrong_move") or "").strip()
        ]
        student_misc = _student_misconceptions_for(state, node_sessions)
        from app.kc_placement import WARMUP_RS_THRESHOLD, retrieval_strength

        rs_val = (
            retrieval_strength(state.stability, state.last_practiced, status=state.status)
            if state is not None
            else None
        )
        lesson_goals = _lesson_goals_for_parent(db, student, goal, node, chosen)
        component_depth, component_depth_label = _component_depth_for_parent(lesson_goals)

        return {
            "id": str(node.id),
            "code": node.code,
            "title": node.title,
            "description": node.description or "",
            "outline": node.outline or "",
            "core_truth": node.core_truth or "",
            "kc_type": None,
            "summary": (node.description or node.title or "").strip(),
            "patch": node.id not in target_ids,
            "status": status,
            "mastery": mastery,
            "child_status": child_status_label(status, mastery, locked=locked),
            "practice_bonus": status == "completed" and mastery != "known",
            "p_known": p_known_val,
            "stability": round(float(state.stability or 0.0), 2) if state is not None else 0.0,
            "retrieval_strength": rs_val,
            "needs_warmup": bool(
                state is not None
                and state.status == "known"
                and rs_val is not None
                and rs_val < WARMUP_RS_THRESHOLD
            ),
            "shown_outcomes": done,
            "total_outcomes": total,
            "finished_blocks": done,
            "total_blocks": total,
            "depth_rungs": depth["depth_rungs"],
            "depth_rungs_total": depth["depth_rungs_total"],
            "passed_outcomes_count": passed_b,
            "helped_outcomes_count": revealed_b,
            "first_try_outcomes_count": first_try_b,
            "passed_blocks_count": passed_b,
            "revealed_blocks_count": revealed_b,
            "first_try_blocks_count": first_try_b,
            "total_attempts": total_attempts,
            "started_at": started_iso,
            "completed_at": completed_iso,
            "updated_at": updated_iso,
            "strengths": strong_val,
            "what_was_strong": strong_val,
            "weaknesses": work_on_val,
            "what_to_work_on": work_on_val,
            "close_text": close_txt,
            "score_justification": just_val,
            "prerequisite_codes": prereqs_in_course,
            "dependent_codes": dependents_by_code.get(node.code, []),
            "misconceptions": authored_misc,
            "student_misconceptions": student_misc,
            "block_details": b_details,
            "result": None if state is None else state.result,
            "goals": lesson_goals,
            "finish_depth": _lesson_finish_depth(goal, node),
            "component_depth": component_depth,
            "component_depth_label": component_depth_label,
        }

    unit_rows = [unit_row(node) for node in everyone]
    target_units = [u for u in unit_rows if not u["patch"]]
    known_cnt = sum(1 for u in target_units if u["status"] == "completed" and u["mastery"] == "known")
    fragile_cnt = sum(1 for u in target_units if u["status"] == "completed" and u["mastery"] == "fragile")
    completed_cnt = sum(1 for u in target_units if u["status"] == "completed")
    in_progress_cnt = sum(1 for u in target_units if u["status"] == "in_progress")
    not_started_cnt = sum(1 for u in target_units if u["status"] == "not_started")
    total_cnt = len(target_units)
    completion_pct = _percent(completed_cnt, total_cnt)

    total_outcomes_cnt = sum(int(u.get("total_outcomes") or u.get("total_blocks") or 0) for u in target_units)
    shown_outcomes_cnt = sum(int(u.get("shown_outcomes") or u.get("finished_blocks") or 0) for u in target_units)
    depth_rungs_cnt = sum(int(u.get("depth_rungs") or 0) for u in target_units)
    first_try_pass_cnt = sum(int(u["first_try_blocks_count"] or 0) for u in target_units)

    timestamps = [
        u["updated_at"]
        for u in unit_rows
        if isinstance(u.get("updated_at"), str) and u["updated_at"]
    ]
    last_active_iso = max(timestamps) if timestamps else None
    accomplishments, opportunities = _synthesize_course_insights(unit_rows)
    star_roll = stars_from_units(target_units)

    external_prereqs: list[str] = []
    for node in targets:
        for pcode in _clean_codes(node.prerequisite_codes):
            if pcode not in everyone_codes and pcode not in external_prereqs:
                external_prereqs.append(pcode)

    from app.course_path import compile_course_path
    from app.kc_placement import _get_course_state, course_warmups, placement_summary

    warmups_due = course_warmups(targets, states)
    placement_info = placement_summary(
        db,
        goal,
        student,
        targets=targets,
        states=states,
        sessions_by_node=sessions,
    )
    lcs_row = _get_course_state(db, student.id, goal.id)
    pstate_dict = lcs_row.placement_state if lcs_row is not None and isinstance(lcs_row.placement_state, dict) else {}
    path_units = compile_course_path(
        db,
        goal,
        student,
        targets=targets,
        unit_rows=unit_rows,
        cards=cards[:CARD_LIMIT],
        warmups_due=warmups_due,
        course_complete=course_complete,
        placement_state=pstate_dict,
    )

    return {
        "course_id": str(goal.id),
        "title": goal.title,
        "description": goal.description or "",
        "audience": goal.audience,
        "kind": goal.kind,
        "minutes": goal.minutes if goal.kind == "time_boxed" else None,
        "course": {
            "id": str(goal.id),
            "code": goal.code,
            "title": goal.title,
            "description": goal.description or "",
            "audience": goal.audience,
            "kind": goal.kind,
            "minutes": goal.minutes if goal.kind == "time_boxed" else None,
        },
        "known": known,
        "total": len(targets),
        "total_count": total_cnt,
        "completed_count": completed_cnt,
        "known_count": known_cnt,
        "fragile_count": fragile_cnt,
        "in_progress_count": in_progress_cnt,
        "not_started_count": not_started_cnt,
        "percent": _percent(known, len(targets)),
        "completion_percent": completion_pct,
        "count_label": f"{known} of {len(targets)}",
        "course_complete": course_complete,
        "next_course": _next_ready_course(db, goal) if course_complete else None,
        "prerequisite_codes": external_prereqs,
        "unlocked": True,
        "total_outcomes_count": total_outcomes_cnt,
        "shown_outcomes_count": shown_outcomes_cnt,
        "depth_rungs_count": depth_rungs_cnt,
        "first_try_pass_count": first_try_pass_cnt,
        **star_roll,
        "last_active_at": last_active_iso,
        "accomplishments": accomplishments,
        "opportunities": opportunities,
        "edges": net_data["edges"],
        "units": unit_rows,
        "ring": [
            {
                "id": str(node.id),
                "code": node.code,
                "title": node.title,
                "kc_type": node.kc_type,
                "status": _ring_status(states, node),
            }
            for node in targets
        ],
        "cards": cards[:CARD_LIMIT],
        "warmups": warmups_due,
        "placement": placement_info,
        "path_units": path_units,
        "learner_notes": __import__("app.item_memory", fromlist=["list_notes"]).list_notes(db, student)["notes"],
        "course_summary": (
            str((lcs_row.course_summary or {}).get("parent") or "")
            if lcs_row is not None and isinstance(lcs_row.course_summary, dict)
            else ""
        ),
    }


def restart_course(db: Session, goal: KcGoal, student: Student) -> dict:
    """Clear this child's progress on the course so it can begin from the first component."""
    if not goal.ready:
        raise HTTPException(status_code=422, detail="This course is not ready.")
    targets = load_targets(db, goal)
    component_ids = [node.id for node in targets]
    if component_ids:
        db.execute(
            delete(KcState).where(
                KcState.student_id == student.id,
                KcState.kc_id.in_(component_ids),
            )
        )
    sessions = list(
        db.scalars(
            select(KcSession).where(
                KcSession.student_id == student.id,
                KcSession.goal_id == goal.id,
            )
        )
    )
    # An in-progress session would resume mid-component. Drop those, and drop leftover
    # redirects, so the next open starts at the first step of the first component.
    drop_ids = [row.id for row in sessions if row.status == "in_progress"]
    for row in sessions:
        if row.status != "in_progress" and row.redirect_kc_id is not None:
            row.redirect_kc_id = None
    if drop_ids:
        db.execute(delete(KcModelPrompt).where(KcModelPrompt.session_id.in_(drop_ids)))
        db.execute(delete(KcMessage).where(KcMessage.session_id.in_(drop_ids)))
        db.execute(delete(KcSession).where(KcSession.id.in_(drop_ids)))
    _start_course_run(db, student.id, goal.id)
    from app.kc_placement import reset_course_placement

    reset_course_placement(db, student.id, goal.id)
    db.flush()
    db.expire_all()
    return progress(db, goal, student)


def _add_message(
    db: Session,
    session: KcSession,
    role: str,
    content: str,
    *,
    step: int | None = None,
    diagram: dict | None = None,
) -> KcMessage:
    current = db.scalar(select(func.max(KcMessage.seq)).where(KcMessage.session_id == session.id)) or 0
    message = KcMessage(
        session_id=session.id,
        role=role,
        content=content,
        seq=int(current) + 1,
        step=int(session.step if step is None else step),
        diagram=diagram if role == "assistant" else None,
    )
    db.add(message)
    db.flush()
    return message



def _get_state(db: Session, student_id: uuid.UUID, node_id: uuid.UUID) -> KcState:
    row = db.scalar(select(KcState).where(KcState.student_id == student_id, KcState.kc_id == node_id))
    if row is None:
        row = KcState(student_id=student_id, kc_id=node_id, status="unknown", stability=0)
        db.add(row)
        db.flush()
    return row


def _bump_encompassed(db: Session, student_id: uuid.UUID, node: KcNode) -> None:
    edges = db.scalars(
        select(KcEdge).where(KcEdge.from_kc == node.id, KcEdge.kind == "encompasses")
    )
    for edge in edges:
        state = _get_state(db, student_id, edge.to_kc)
        state.stability = round(float(state.stability or 0) + float(edge.weight or ENCOMPASS_WEIGHT), 2)
        if state.status == "unknown":
            state.status = "fragile"
        state.last_practiced = _now()


def _session_messages(db: Session, session: KcSession) -> list[KcMessage]:
    return list(
        db.scalars(select(KcMessage).where(KcMessage.session_id == session.id).order_by(KcMessage.seq))
    )


def _tutor_meta_dict(profile) -> dict:
    return {
        "tutor_profile_id": str(getattr(profile, "id", None) or "default"),
        "tutor_name": str(getattr(profile, "name", None) or "Default"),
        "tutor_slug": str(getattr(profile, "slug", None) or getattr(profile, "id", None) or "default"),
        "tutor_description": str(
            profile.description
            if getattr(profile, "description", None) is not None
            else DEFAULT_TUTOR_DESCRIPTION
        ),
        "avatar_preset": normalize_avatar_preset(
            getattr(profile, "avatar_preset", "default_circle"),
            strict=False,
        ),
        "avatar_url": getattr(profile, "avatar_url", None),
    }


def session_out(db: Session, session: KcSession) -> dict:
    if str(session.recipe or "") != "item_walk":
        raise HTTPException(status_code=422, detail="This lesson uses the goals tutor.")
    from app.item_loop import item_session_out

    return item_session_out(db, session)


def open_session(
    db: Session,
    student: Student,
    goal: KcGoal,
    node: KcNode,
    *,
    tutor_profile_id: str | int | None = None,
    fast_open: bool = False,
) -> KcSession:
    from app.item_loop import open_item_session

    return open_item_session(
        db, student, goal, node, tutor_profile_id=tutor_profile_id, fast_open=fast_open
    )

def _row(name: str, value: object, layer: str) -> dict[str, str]:
    return {"name": name, "value": "" if value is None else str(value), "layer": layer}


def _state_row(db: Session, student: Student | None, node: KcNode | None) -> KcState | None:
    if student is None or node is None:
        return None
    return db.scalar(select(KcState).where(KcState.student_id == student.id, KcState.kc_id == node.id))


def _others_known(db: Session, student: Student | None, goal: KcGoal | None, node: KcNode | None) -> bool:
    if student is None or goal is None:
        return False
    for target in load_targets(db, goal):
        if node is not None and target.id == node.id:
            continue
        state = _state_row(db, student, target)
        if not _state_settled(state):
            return False
    return True


def _state_settled(state: KcState | None) -> bool:
    if state is None:
        return False
    if state.status in {"known", "fragile"}:
        return True
    result = state.result if isinstance(state.result, dict) else {}
    return str(result.get("verdict") or "") == "unassessed"


def tutor_variables(
    db: Session,
    *,
    student_id: uuid.UUID | None = None,
    course_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    tutor_profile_id: str | int | None = None,
) -> list[dict[str, str]]:
    """Named inputs for the current goals lesson."""
    del student_id, course_id, tutor_profile_id
    session = db.get(KcSession, session_id) if session_id is not None else None
    if session_id is not None and session is None:
        raise HTTPException(status_code=404, detail="That session is not open.")
    if session is None:
        return []
    if str(session.recipe or "") != "item_walk":
        raise HTTPException(status_code=422, detail="This lesson uses the goals tutor.")
    from app.item_loop import item_variables

    return item_variables(db, session)

def prompt_for(db: Session, session: KcSession, pending_answer: str = "") -> dict:
    if str(session.recipe or "") != "item_walk":
        raise HTTPException(status_code=422, detail="This lesson uses the goals tutor.")
    from app.item_loop import item_prompt_for

    return item_prompt_for(db, session, pending_answer)

def _mark_known(db: Session, session: KcSession, node: KcNode) -> None:
    from app.kc_placement import initial_stability_for_session

    state = _get_state(db, session.student_id, node.id)
    weighted_stability = initial_stability_for_session(session)
    if state.status != "known":
        state.status = "known"
        state.stability = round(max(float(state.stability or 0), weighted_stability), 2)
        state.last_practiced = _now()
        _bump_encompassed(db, session.student_id, node)
        session.score = PASS_SCORE
        return
    state.stability = round(max(float(state.stability or 0), weighted_stability), 2)
    state.last_practiced = _now()
    if session.score is None:
        session.score = PASS_SCORE


def _mark_fragile(db: Session, session: KcSession, node: KcNode) -> None:
    state = _get_state(db, session.student_id, node.id)
    state.status = "fragile"
    state.last_practiced = _now()
    session.score = MISS_SCORE


def turn(
    db: Session,
    session: KcSession,
    answer: str,
    turn_id: str | None = None,
    revision: int | None = None,
    intent: str | None = None,
    item_id: str | None = None,
    check_id: str | None = None,
    choice_index: int | None = None,
    sureness: str | None = None,
    depth: str | None = None,
) -> dict:
    """Return the layer bundle. A turn id claims the answer and leaves the line for the decision."""
    if str(session.recipe or "") != "item_walk":
        raise HTTPException(status_code=422, detail="This lesson uses the goals tutor.")
    from app.item_loop import item_turn

    return item_turn(
        db,
        session,
        {
            "answer": answer,
            "turn_id": turn_id,
            "revision": revision,
            "intent": intent,
            "item_id": item_id,
            "depth": depth,
            "check_id": check_id,
            "choice_index": choice_index,
            "sureness": sureness,
        },
    )


def apply_decision(db: Session, session: KcSession, body: dict) -> dict:
    """Check the model's decision and write mastery, edges, and the reply."""
    if str(session.recipe or "") != "item_walk":
        raise HTTPException(status_code=422, detail="This lesson uses the goals tutor.")
    from app.item_loop import apply_item_decision

    return apply_item_decision(db, session, body)

def _chat_message_out(message: KcMessage) -> dict:
    from app.lesson_diagram import stored_lesson_diagram

    row = {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "seq": message.seq,
        "created_at": message.created_at,
    }
    diagram = stored_lesson_diagram(getattr(message, "diagram", None))
    if diagram is not None:
        row["diagram"] = diagram
    return row



def _chat_step_label(
    node: KcNode | None,
    step: int,
    goal: KcGoal | None = None,
    active_block_state: dict | None = None,
) -> str:
    del step, goal, active_block_state
    if node is None:
        return "This step"
    return (node.title or "").strip() or "This step"

def _chat_load_options():
    return (
        selectinload(KcSession.messages),
        selectinload(KcSession.prompts),
        selectinload(KcSession.student),
        selectinload(KcSession.goal),
        selectinload(KcSession.component),
    )


def kc_prompt_out(row: KcModelPrompt) -> dict:
    return {
        "id": row.id,
        "session_id": row.session_id,
        "message_id": row.message_id,
        "seq": row.seq,
        "system_prompt": row.system_prompt,
        "messages": list(row.messages or []),
        "model": row.model,
        "rubric_met": [str(item) for item in (row.rubric_met or [])],
        "misconception": row.misconception,
        "decision": row.decision if isinstance(row.decision, dict) else None,
        "created_at": row.created_at,
    }


def _session_tutor_model(session: KcSession) -> str:
    latest = ""
    for row in reversed(list(session.prompts or [])):
        chosen = str(getattr(row, "model", "") or "").strip()
        if chosen:
            latest = chosen
            break
    configured = effective_child_profile(session.student)["tutor_model"]
    return latest or configured


def _chat_summary(
    session: KcSession,
    *,
    safety_event_count: int = 0,
    unreviewed_safety_count: int = 0,
) -> dict:
    node = session.component
    goal = session.goal
    return {
        "id": session.id,
        "student_id": session.student_id,
        "student_display_name": session.student.display_name,
        "course_id": session.goal_id,
        "course_code": goal.code if goal is not None else "",
        "course_title": goal.title if goal is not None else "",
        "kc_id": session.kc_id,
        "kc_code": node.code if node is not None else "",
        "kc_title": node.title if node is not None else "",
        "kc_type": node.kc_type if node is not None else None,
        "recipe": session.recipe,
        "step": session.step,
        "step_label": _chat_step_label(node, session.step, session.goal, session.active_block_state),
        "status": session.status,
        "score": session.score,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
        "message_count": len(session.messages),
        "safety_event_count": safety_event_count,
        "unreviewed_safety_count": unreviewed_safety_count,
        "tutor_model": _session_tutor_model(session),
    }


def kc_chat_summaries(db: Session, student_id: uuid.UUID | None, *, include_test: bool = False) -> list[dict]:
    stmt = select(KcSession).options(*_chat_load_options()).order_by(KcSession.updated_at.desc())
    if student_id is not None:
        stmt = stmt.where(KcSession.student_id == student_id)
    if not include_test:
        real_ids = select(Student.id).where(Student.is_test.is_(False))
        stmt = stmt.where(KcSession.student_id.in_(real_ids))
    rows = db.scalars(stmt).unique().all()
    counts = safety_counts(db, [row.id for row in rows], include_test=include_test)
    summaries = []
    for row in rows:
        total, unreviewed = counts.get(row.id, (0, 0))
        summaries.append(
            _chat_summary(row, safety_event_count=total, unreviewed_safety_count=unreviewed)
        )
    return summaries


def kc_chat_detail(db: Session, session_id: uuid.UUID) -> dict:
    session = db.scalar(
        select(KcSession).options(*_chat_load_options()).where(KcSession.id == session_id)
    )
    if session is None:
        raise HTTPException(status_code=404, detail="That chat was not found.")
    node = session.component
    goal = session.goal
    return {
        "id": session.id,
        "status": session.status,
        "recipe": session.recipe,
        "step": session.step,
        "step_label": _chat_step_label(node, session.step, session.goal, session.active_block_state),
        "score": session.score,
        "attempts": session.attempts,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
        "tutor_model": _session_tutor_model(session),
        "student": student_out(session.student).model_dump(),
        "course": {
            "id": session.goal_id,
            "code": goal.code if goal is not None else "",
            "title": goal.title if goal is not None else "",
        },
        "component": {
            "id": session.kc_id,
            "code": node.code if node is not None else "",
            "title": node.title if node is not None else "",
            "kc_type": node.kc_type if node is not None else None,
        },
        "messages": [_chat_message_out(message) for message in session.messages],
        "map_outlines": __import__("app.item_loop", fromlist=["session_map_outlines"]).session_map_outlines(session),
        "prompts": [kc_prompt_out(row) for row in session.prompts],
        "token_usage": session_token_usage(db, session.id),
        "tester_notes": tester_notes_for_session(db, session),
    }


def tester_note_out(row: KcTesterNote, *, course_title: str = "", kc_title: str = "") -> dict:
    return {
        "id": row.id,
        "created_at": row.created_at,
        "session_id": row.session_id,
        "anchor_message_id": row.anchor_message_id,
        "anchor_seq": row.anchor_seq,
        "student_id": row.student_id,
        "display_name": row.display_name,
        "goal_id": row.goal_id,
        "course_title": course_title,
        "kc_id": row.kc_id,
        "kc_title": kc_title,
        "step_label": row.step_label,
        "active_block_type": row.active_block_type,
        "active_substep_label": row.active_substep_label,
        "reply_in_flight": bool(row.reply_in_flight),
        "note": row.note,
        "suggestion": row.suggestion or "",
        "tutor_profile_id": row.tutor_profile_id,
        "tutor_model": row.tutor_model or "",
    }


def tester_notes_for_session(db: Session, session: KcSession) -> list[dict]:
    rows = db.scalars(
        select(KcTesterNote)
        .where(KcTesterNote.session_id == session.id)
        .order_by(KcTesterNote.created_at, KcTesterNote.id)
    ).all()
    goal = session.goal
    node = session.component
    course_title = goal.title if goal is not None else ""
    kc_title = node.title if node is not None else ""
    return [tester_note_out(row, course_title=course_title, kc_title=kc_title) for row in rows]


def save_tester_note(
    db: Session,
    session: KcSession,
    *,
    note: str,
    suggestion: str = "",
    anchor_message_id: uuid.UUID | None = None,
    reply_in_flight: bool = False,
) -> dict:
    """Store one tester note on this lesson. The transcript is left unchanged."""
    student = db.get(Student, session.student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="That child was not found.")
    anchor = None
    if anchor_message_id is not None:
        anchor = db.get(KcMessage, anchor_message_id)
        if anchor is None or anchor.session_id != session.id:
            raise HTTPException(status_code=400, detail="That message is not part of this chat.")
    live = session_out(db, session)
    row = KcTesterNote(
        session_id=session.id,
        anchor_message_id=anchor.id if anchor is not None else None,
        anchor_seq=anchor.seq if anchor is not None else None,
        student_id=session.student_id,
        display_name=student.display_name,
        goal_id=session.goal_id,
        kc_id=session.kc_id,
        step_label=str(live.get("step_label") or ""),
        active_block_type=str(live.get("active_block_type") or ""),
        active_substep_label=str(live.get("active_substep_label") or ""),
        reply_in_flight=reply_in_flight,
        note=note,
        suggestion=suggestion,
        tutor_profile_id=session.tutor_profile_id,
        tutor_model=str(live.get("tutor_model") or ""),
    )
    db.add(row)
    db.flush()
    goal = db.get(KcGoal, session.goal_id)
    node = db.get(KcNode, session.kc_id)
    return tester_note_out(
        row,
        course_title=goal.title if goal is not None else "",
        kc_title=node.title if node is not None else "",
    )


def list_tester_notes(
    db: Session,
    *,
    student_id: uuid.UUID | None = None,
    course_id: uuid.UUID | None = None,
    include_test: bool = True,
) -> list[dict]:
    stmt = (
        select(KcTesterNote, KcGoal.title, KcNode.title)
        .join(KcGoal, KcGoal.id == KcTesterNote.goal_id)
        .join(KcNode, KcNode.id == KcTesterNote.kc_id)
        .order_by(KcTesterNote.created_at.desc(), KcTesterNote.id.desc())
    )
    if student_id is not None:
        stmt = stmt.where(KcTesterNote.student_id == student_id)
    if course_id is not None:
        stmt = stmt.where(KcTesterNote.goal_id == course_id)
    if not include_test:
        real_ids = select(Student.id).where(Student.is_test.is_(False))
        stmt = stmt.where(KcTesterNote.student_id.in_(real_ids))
    rows = db.execute(stmt).all()
    return [
        tester_note_out(note, course_title=course_title or "", kc_title=kc_title or "")
        for note, course_title, kc_title in rows
    ]


def append_kc_model_prompt(
    db: Session,
    session: KcSession,
    system_prompt: str,
    messages: list,
    model: str,
    message_id: uuid.UUID | None = None,
    rubric_met: list | None = None,
    misconception: str | None = None,
    decision: dict | None = None,
) -> KcModelPrompt:
    linked = None
    if message_id is not None:
        linked = db.get(KcMessage, message_id)
        if linked is None or linked.session_id != session.id:
            raise HTTPException(status_code=400, detail="That message is not part of this chat.")
    stored_model = (model or "").strip()
    if not stored_model:
        student = db.get(Student, session.student_id)
        stored_model = effective_child_profile(student)["tutor_model"]
    # Concurrent attempts on one answer may both have real provider calls to log.
    # Serialize this short insert so each call gets its own prompt sequence.
    db.scalar(select(KcSession.id).where(KcSession.id == session.id).with_for_update())
    seq = db.scalar(select(func.max(KcModelPrompt.seq)).where(KcModelPrompt.session_id == session.id))
    row = KcModelPrompt(
        session_id=session.id,
        message_id=linked.id if linked is not None else None,
        seq=(seq or 0) + 1,
        system_prompt=system_prompt,
        messages=messages,
        model=stored_model,
        rubric_met=[str(item) for item in (rubric_met or []) if str(item).strip()],
        misconception=(misconception or "").strip() or None,
        decision=decision if isinstance(decision, dict) else None,
    )
    db.add(row)
    db.flush()
    return row


def claim_speech_opening(db: Session, session: KcSession, turn_id: str, revision: int | None) -> dict:
    """Reserve the opening key. The generated key is written later, by the owner only."""
    claimed = claim_speech(db, session, turn_id=turn_id, revision=revision)
    body = {
        "replayed": bool(claimed.get("replayed")),
        "held": bool(claimed.get("held")),
        "opening_key": claimed.get("opening_key"),
        "revision": int(session.revision or 0),
    }
    if claimed.get("session"):
        body["session"] = claimed["session"]
    return body


def commit_speech_opening(
    db: Session,
    session: KcSession,
    *,
    turn_id: str,
    content: str,
    generated_mcq: dict | None,
    safety_flag: str,
    item_decision: dict | None = None,
) -> dict:
    """Write the opening once. A late worker keeps the first key and the first reply."""
    owner = speech_commit_owner(db, session, turn_id)
    if not owner.get("write"):
        if isinstance(owner.get("result"), dict):
            return owner["result"]
        raise HTTPException(status_code=409, detail="The opening is already in progress.")
    result = record_speech(db, session, content, generated_mcq, safety_flag, item_decision)
    return seal_receipt(db, session, owner.get("receipt"), result)



def record_speech(
    db: Session,
    session: KcSession,
    content: str,
    generated_mcq: dict | None = None,
    safety_flag: str = "none",
    item_decision: dict | None = None,
) -> dict:
    """Store the model's wording of the current step. Scoring stays in turn."""
    del generated_mcq
    if str(session.recipe or "") != "item_walk":
        raise HTTPException(status_code=422, detail="This lesson uses the goals tutor.")
    from app.item_loop import record_item_opening

    return record_item_opening(db, session, content, item_decision, safety_flag)

def mark_node_complete(db: Session, node: KcNode) -> KcNode:
    gaps = gaps_for(node, set(_nodes_by_code(db)))
    if gaps:
        raise HTTPException(status_code=422, detail=gaps)
    node.marked_complete = True
    node.updated_at = _now()
    db.flush()
    return node



def course_of_node(db: Session, node: KcNode) -> tuple[KcGoal, list[KcNode]]:
    for candidate in db.scalars(select(KcGoal)):
        targets = load_targets(db, candidate)
        if any(item.id == node.id for item in targets) or any(
            item.id == node.id for item in load_patches(db, targets)
        ):
            return candidate, load_targets(db, candidate)
    raise HTTPException(status_code=422, detail="Draft a component that is on a course.")

def describe_component(
    *,
    title: str,
    kc_type: str | None,
    core_truth: str,
    rubric: list,
    misconceptions: list,
    prerequisite_codes: list,
    encompasses_codes: list,
    type_fields: dict,
) -> str:
    checks = [str(item) for item in (rubric or []) if str(item).strip()]
    wrongs = []
    for item in misconceptions or []:
        if not isinstance(item, dict):
            continue
        wrong = str(item.get("wrong_move") or "").strip()
        broken = str(item.get("broken_kc") or "").strip()
        if wrong or broken:
            wrongs.append(f"{wrong} ({broken})" if broken else wrong)
    lines = [
        f"Title: {title}",
        f"Core truth: {(core_truth or '').strip() or 'none'}",
        "Rubric: " + ("; ".join(checks) if checks else "none"),
        "Wrong moves: " + ("; ".join(wrongs) if wrongs else "none"),
        "Prerequisites: " + (", ".join(_clean_codes(prerequisite_codes)) or "none"),
        "Encompasses: " + (", ".join(_clean_codes(encompasses_codes)) or "none"),
    ]
    fields = type_fields or {}
    for key in TYPE_KEYS.get(kc_type or "", ()):
        label = FIELD_LABELS.get(key, key)
        value = fields.get(key)
        if isinstance(value, list):
            shown = ", ".join(str(item) for item in value if str(item).strip()) or "none"
        elif value is None or str(value).strip() == "":
            shown = "none"
        else:
            shown = str(value)
        lines.append(f"{label}: {shown}")
    return "\n".join(lines)


def mirror_text(node: KcNode) -> str:
    return describe_component(
        title=node.title,
        kc_type=node.kc_type,
        core_truth=node.core_truth or "",
        rubric=list(node.rubric or []),
        misconceptions=list(node.misconceptions or []),
        prerequisite_codes=list(node.prerequisite_codes or []),
        encompasses_codes=list(node.encompasses_codes or []),
        type_fields=dict(node.type_fields or {}),
    )


def _course_topic_fields(item: dict) -> tuple[str, str, list, bool]:
    """Summary, outline, pairs, and whether this payload names the new fields."""
    from app.kc_model import clean_pairs, split_brief

    description = str(item.get("description") or "").strip()
    sent_outline = "outline" in item and item.get("outline") is not None
    sent_topics = "topics" in item and item.get("topics") is not None
    if not sent_outline and not sent_topics:
        split = split_brief(description)
        if split is not None:
            return split["description"], split["outline"], split["topics"], True
        return description, "", [], False
    outline = str(item.get("outline") or "").strip() if sent_outline else ""
    topics = clean_pairs(item.get("topics")) if sent_topics else []
    return description, outline, topics, True


def _assign_topic_fields(node: KcNode, body: dict) -> None:
    """Store the summary, the outline, and the pairs.

    A three-line description is split once when the new fields were not sent.
    A description that does not match stays the summary.
    """
    from app.kc_model import clean_pairs, split_brief

    sent_outline = "outline" in body and body.get("outline") is not None
    sent_topics = "topics" in body and body.get("topics") is not None
    if "description" in body and body.get("description") is not None:
        node.description = str(body.get("description") or "").strip()
    if sent_outline:
        node.outline = str(body.get("outline") or "").strip()
    if sent_topics:
        node.topics = clean_pairs(body.get("topics"))
    if sent_outline or sent_topics:
        return
    split = split_brief(node.description or "")
    if split is None:
        return
    node.description = split["description"]
    node.outline = split["outline"]
    node.topics = split["topics"]









def _creator_rows(db: Session, node_id: uuid.UUID) -> list[KcCreatorMessage]:
    return list(
        db.scalars(
            select(KcCreatorMessage)
            .where(KcCreatorMessage.node_id == node_id)
            .order_by(KcCreatorMessage.seq)
        )
    )


def _latest_draft(messages: list[KcCreatorMessage]) -> dict | None:
    for message in reversed(messages):
        if message.role == "assistant" and message.draft and not message.applied:
            return dict(message.draft)
    return None


def _creator_out(message: KcCreatorMessage) -> dict:
    return {
        "id": str(message.id),
        "role": message.role,
        "content": message.content,
        "seq": message.seq,
        "draft": message.draft,
        "applied": message.applied,
    }


def creator_thread(db: Session, node: KcNode) -> dict:
    messages = _creator_rows(db, node.id)
    return {
        "node_id": str(node.id),
        "mirror": mirror_text(node),
        "messages": [_creator_out(message) for message in messages],
        "draft": _latest_draft(messages),
    }


def _add_creator_message(
    db: Session,
    node: KcNode,
    role: str,
    content: str,
    *,
    draft: dict | None = None,
    applied: bool = False,
) -> KcCreatorMessage:
    current = db.scalar(
        select(func.max(KcCreatorMessage.seq)).where(KcCreatorMessage.node_id == node.id)
    ) or 0
    message = KcCreatorMessage(
        node_id=node.id,
        role=role,
        content=content,
        seq=int(current) + 1,
        draft=draft,
        applied=applied,
    )
    db.add(message)
    db.flush()
    return message



def _creator_standard_codes(goal: KcGoal, node: KcNode) -> list[str] | None:
    """None when the course has no standard. An empty list marks an extension."""
    if not read_statements(goal.standards):
        return None
    return [str(code) for code in (node.standards or []) if str(code).strip()]



def creator_prompt_for(
    db: Session,
    node: KcNode,
    message: str,
    model: str,
) -> dict:
    from app.item_creator import goals_bundle
    from app.item_spec import done_rule_of
    from app.kc_pipeline import position_text
    from app.mastery import spec_for_draft

    goal, ordered = course_of_node(db, node)
    spec = spec_for_draft(None, getattr(node, "mastery_spec", None)) or _blueprint_spec(goal, node.code)
    blueprint = goal.blueprint if isinstance(goal.blueprint, dict) else {}
    siblings = _sibling_rows(db, goal, node, ordered)
    by_code = {item["code"]: item for item in siblings}
    builds_on = [by_code[code] for code in _clean_codes(node.prerequisite_codes) if code in by_code]
    leads_to = [item for item in siblings if node.code in item["prerequisite_codes"]]
    bundle = goals_bundle(
        course={
            "title": goal.title,
            "audience": goal.audience,
            "brief": goal.brief or "",
            "map_outlines": __import__("app.map_crop", fromlist=["check_course_outlines"]).check_course_outlines(
                getattr(goal, "map_outlines", None)
            ),
            "pending_map_outline": __import__("app.map_crop", fromlist=["check_pending_outline"]).check_pending_outline(
                getattr(goal, "pending_map_outline", None)
            ),
        },
        node={
            "title": node.title,
            "description": node.description or "",
            "prerequisites": list(node.prerequisite_codes or []),
            "claims": list((spec or {}).get("claims") or []),
        },
        outcomes=list(goal.outcomes or []),
        rule=done_rule_of(goal),
        position=position_text(blueprint, node.code) if blueprint else "",
        model=model,
        siblings=siblings,
        builds_on=builds_on,
        leads_to=leads_to,
    )
    standards = _creator_standard_codes(goal, node)
    extra = []
    if standards is not None and not standards:
        extra.append("This component is an extension.")
    elif standards:
        extra.append("Standard codes this component covers: " + ", ".join(standards) + ".")
    if extra:
        bundle["system_prompt"] = bundle["system_prompt"] + "\n" + "\n".join(extra)
    del message
    return bundle

def _sibling_rows(db: Session, goal: KcGoal, node: KcNode, ordered: list[KcNode]) -> list[dict]:
    """The other components with their codes, titles, and one-line summaries."""
    from app.kc_pipeline import components_of

    blueprint = goal.blueprint if isinstance(goal.blueprint, dict) else {}
    planned = {item["code"]: item.get("summary") or "" for item in components_of(blueprint)} if blueprint else {}
    patches = load_patches(db, ordered)
    rows: list[dict] = []
    for item in [*ordered, *patches]:
        if item.id == node.id:
            continue
        rows.append(
            {
                "code": item.code,
                "title": item.title,
                "summary": planned.get(item.code) or _first_sentence(item.description or ""),
                "prerequisite_codes": _clean_codes(item.prerequisite_codes),
            }
        )
    return rows


def _other_codes(db: Session, node: KcNode, ordered: list[KcNode]) -> list[str]:
    patches = load_patches(db, ordered)
    return [item.code for item in [*ordered, *patches] if item.id != node.id]


@dataclass(frozen=True)
class BrokenKcRepair:
    """One misconception whose broken_kc was not a code on this course."""

    rejected: str
    allowed: tuple[str, ...]
    dropped: bool


@dataclass(frozen=True)
class MixRepair:
    """A synthesis mix that was not two different other-component codes.

    kept is the other-component codes that stay. An empty kept means the mix
    was cleared. A sibling the model did not name is never added.
    """

    mix_a: str
    mix_b: str
    allowed: tuple[str, ...]
    kept: tuple[str, ...]


def _et_stamp(moment: datetime | None = None) -> str:
    """A clock time in America/New_York, labeled ET."""
    current = moment or _now()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M:%S ET")


def append_history(record: KcNode | KcGoal, line: str) -> None:
    """Add one line. Earlier lines stay."""
    text = line.strip()
    if not text:
        return
    current = str(record.history or "").strip()
    record.history = f"{current}\n{text}" if current else text


def _repair_line(repair: BrokenKcRepair, stamp: str) -> str:
    allowed = ", ".join(repair.allowed) if repair.allowed else "none"
    issue = (
        f'broken_kc "{repair.rejected}" is not another component on this course. '
        f"Allowed codes: {allowed}."
    )
    if repair.dropped:
        change = (
            f'Changed broken_kc from "{repair.rejected}" to removed '
            "(that misconception was dropped because a code is required)"
        )
    else:
        change = f'Changed broken_kc from "{repair.rejected}" to ""'
    return f"{stamp} Warning: {issue} {change} so creation could continue."


def _mix_repair_line(repair: MixRepair, stamp: str) -> str:
    allowed = ", ".join(repair.allowed) if repair.allowed else "none"
    issue = (
        f'mix_a "{repair.mix_a}" and mix_b "{repair.mix_b}" are not two different other components. '
        f"Allowed codes: {allowed}."
    )
    if repair.kept:
        kept = " and ".join(f'"{code}"' for code in repair.kept)
        change = f'Changed mixes from "{repair.mix_a}" and "{repair.mix_b}" to {kept}'
    else:
        change = (
            f'Changed mixes from "{repair.mix_a}" and "{repair.mix_b}" to cleared (kept nothing)'
        )
    return f"{stamp} Warning: {issue} {change} so creation could continue."


def _log_mix(action: str, node_id: str, mix_a: str, mix_b: str, other_codes: list[str]) -> None:
    """Log a mix rejection or repair. Codes and the node id only."""
    allowed = ", ".join(other_codes) if other_codes else "none"
    logger.warning(
        "kc mix %s node_id=%s mix_a=%r mix_b=%r allowed=%s",
        action,
        node_id,
        mix_a,
        mix_b,
        allowed,
    )


def _mix_rejection_detail(mix_a: str, mix_b: str, other_codes: list[str]) -> str:
    allowed = ", ".join(other_codes) if other_codes else "none"
    return (
        "Recommend two different components for the mix. "
        f'Rejected: "{mix_a}" and "{mix_b}". Allowed codes: {allowed}.'
    )


def record_repairs(
    node: KcNode,
    goal: KcGoal,
    repairs: list[BrokenKcRepair],
    mix_repair: MixRepair | None = None,
) -> None:
    if not repairs and mix_repair is None:
        return
    stamp = _et_stamp()
    for repair in repairs:
        line = _repair_line(repair, stamp)
        append_history(node, line)
        append_history(goal, line)
    if mix_repair is not None:
        line = _mix_repair_line(mix_repair, stamp)
        append_history(node, line)
        append_history(goal, line)


def record_ai_push(db: Session, node: KcNode) -> None:
    """The creator push wrote an AI draft onto this component."""
    goal, _ordered = course_of_node(db, node)
    line = f"{_et_stamp()} Push from AI."
    append_history(node, line)
    append_history(goal, line)


def misconceptions_for_course(
    items: list[dict], other_codes: list[str]
) -> tuple[list[dict], list[BrokenKcRepair]]:
    """A course with no other component keeps no misconceptions.

    The creator schema still marks that case with maxItems 0. The model call
    no longer sends that bound, so the cap is applied here.
    """
    if not other_codes:
        return [], []
    return _repair_broken_kc(items, other_codes)


def _repair_broken_kc(
    items: list[dict], other_codes: list[str]
) -> tuple[list[dict], list[BrokenKcRepair]]:
    """Keep a code the model chose. Clear or drop one it did not.

    A required code (the course has other components) cannot be stored blank,
    so that misconception is dropped. Otherwise broken_kc is cleared to "".
    A sibling code is never substituted.
    """
    allowed = set(other_codes)
    requires_code = bool(other_codes)
    kept: list[dict] = []
    repairs: list[BrokenKcRepair] = []
    for item in items:
        broken = str(item.get("broken_kc") or "")
        wrong = str(item.get("wrong_move") or "")
        if broken in allowed:
            kept.append({"wrong_move": wrong, "broken_kc": broken})
            continue
        if not broken and not requires_code:
            kept.append({"wrong_move": wrong, "broken_kc": ""})
            continue
        repairs.append(
            BrokenKcRepair(rejected=broken, allowed=tuple(other_codes), dropped=requires_code)
        )
        if requires_code:
            continue
        kept.append({"wrong_move": wrong, "broken_kc": ""})
    return kept, repairs


def _repair_mixes(
    mix_a: object, mix_b: object, other_codes: list[str]
) -> tuple[list[str], MixRepair | None]:
    """Keep two different other codes the model named. Do not invent a sibling.

    Drop a repeated code, a title, this component's code, or any other value
    that is not an other-component code. When two different other codes exist,
    a pair is kept only from codes the model actually named. If those names
    are not two different allowed codes, the mix is cleared. When fewer than
    two other components exist, a pair is not required: invalid values are
    dropped and any allowed code the model named is kept. Empty mixes are valid.
    """
    submitted_a = "" if mix_a is None else str(mix_a).strip()
    submitted_b = "" if mix_b is None else str(mix_b).strip()
    allowed = set(other_codes)

    def valid(code: str) -> bool:
        return bool(code) and code in allowed

    chosen: list[str] = []
    for code in (submitted_a, submitted_b):
        if valid(code) and code not in chosen:
            chosen.append(code)

    if len(other_codes) >= 2:
        if len(chosen) >= 2:
            return chosen[:2], None
        if not submitted_a and not submitted_b:
            return [], None
        return [], MixRepair(
            mix_a=submitted_a,
            mix_b=submitted_b,
            allowed=tuple(other_codes),
            kept=(),
        )

    if all(not code or valid(code) for code in (submitted_a, submitted_b)):
        return [code for code in (submitted_a, submitted_b) if code], None
    return chosen, MixRepair(
        mix_a=submitted_a,
        mix_b=submitted_b,
        allowed=tuple(other_codes),
        kept=tuple(chosen),
    )


def note_component_saved(db: Session, node: KcNode) -> None:
    for message in _creator_rows(db, node.id):
        if message.draft and not message.applied:
            message.applied = True
    _add_creator_message(db, node, "assistant", SAVED_NOTE, applied=True)
