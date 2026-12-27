"""Courses a parent started from the parent portal: list, create, delete a draft, and save the builder shell.

There is no login, so created_by_parent_id is a label and a filter, not a lock.
The admin KC pages still list and edit these courses. Nothing here calls a model.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.kc import AUDIENCES, create_course, load_targets, readiness_problems, remove_kc_course, update_course
from app.kc_course_draft import lesson_flags, pipeline_out
from app.kc_pipeline import INTAKE_TEXT_FIELDS
from app.models import KcGoal, KcSession, Parent
from app.parents import parent_or_404

PARENT_COURSE_TIER = "custom"
NOT_OWNER = "Only the parent who made this course can delete it."
NOT_OWNER_OPEN = "Only the parent who made this course can open it."
WAS_PUBLISHED = "This course has been published, so it cannot be deleted here."
CHILD_STARTED = "A child has started this course, so it cannot be deleted."
LIVE_COURSE = "This course is on the children's list. Changing it comes later."
PARENT_SHELL_KEY = "parent_shell"
PARENT_LESSON_CAP = 25
BUILDER_STEPS = ("describe", "shape", "outline", "build", "review")
BUILDER_MODELS = (
    "gpt-4o-mini",
    "gpt-4o",
    "gpt-4.1-mini",
    "gpt-4.1",
    "gpt-6.1-sol",
    "gpt-6-luna",
    "~deepseek/deepseek-flash-latest",
)
DEFAULT_BUILDER_MODEL = "gpt-6-luna"
DESCRIBE_PHASES = ("", "reading", "briefing", "form")
READ_REQUEST_RULES = (
    "You read a parent's note about a course for their child. "
    "Return a short course name, one sentence for what the child will be able to do by the end, "
    "and any examples or interests the parent named. "
    "Use only what the parent wrote. Do not invent a hobby, a standard, or an age. "
    "Leave interests empty when the parent named none. "
    "The child's age is already known and is not part of your reply."
)
READ_REQUEST_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string"},
        "goal": {"type": "string"},
        "interests": {"type": "string"},
    },
    "required": ["title", "goal", "interests"],
}


class ParentCourseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=2000)
    audience: str = "9-11"


class ParentCourseOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    audience: str
    lesson_count: int
    status: Literal["draft", "published"]
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    can_delete: bool
    delete_blocked: str


def _started_course_ids(db: Session, goal_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    """Courses with at least one tutor session, for any child."""
    if not goal_ids:
        return set()
    return set(db.scalars(select(KcSession.goal_id).where(KcSession.goal_id.in_(goal_ids)).distinct()))


def delete_blocked_reason(goal: KcGoal, parent_id: uuid.UUID, *, started: bool) -> str:
    """Why this parent cannot delete the course. Empty when they can."""
    if goal.created_by_parent_id != parent_id:
        return NOT_OWNER
    if goal.ready or goal.published_at is not None:
        return WAS_PUBLISHED
    if started:
        return CHILD_STARTED
    return ""


def _course_out(goal: KcGoal, parent_id: uuid.UUID, *, started: bool) -> ParentCourseOut:
    blocked = delete_blocked_reason(goal, parent_id, started=started)
    return ParentCourseOut(
        id=goal.id,
        title=goal.title,
        description=goal.description or "",
        audience=goal.audience,
        lesson_count=len(goal.target_kc_ids or []),
        status="published" if goal.ready else "draft",
        published_at=goal.published_at,
        created_at=goal.created_at,
        updated_at=goal.updated_at,
        can_delete=not blocked,
        delete_blocked=blocked,
    )


def list_parent_courses(db: Session, parent_id: uuid.UUID) -> list[ParentCourseOut]:
    """The parent's own courses. Drafts come first, newest save first, then published by title."""
    parent_or_404(db, parent_id)
    goals = list(db.scalars(select(KcGoal).where(KcGoal.created_by_parent_id == parent_id)))
    started = _started_course_ids(db, [goal.id for goal in goals])
    drafts = sorted((goal for goal in goals if not goal.ready), key=lambda goal: goal.updated_at, reverse=True)
    published = sorted((goal for goal in goals if goal.ready), key=lambda goal: (goal.title.lower(), goal.created_at))
    return [_course_out(goal, parent_id, started=goal.id in started) for goal in [*drafts, *published]]


def create_parent_course(db: Session, parent_id: uuid.UUID, body: ParentCourseCreate) -> ParentCourseOut:
    """Start an empty draft. It has no lessons and is not on any child's list."""
    parent = parent_or_404(db, parent_id)
    title = " ".join(body.title.split())
    if not title:
        raise HTTPException(status_code=422, detail="Name the course.")
    if body.audience not in AUDIENCES:
        raise HTTPException(status_code=422, detail="Ages are 6-8, 9-11, 12-14, 15-17, or 18+.")
    goal = create_course(
        db,
        title=title,
        description=body.description,
        audience=body.audience,
        kind="mastery",
        minutes=None,
        code=None,
        lesson_format="items",
    )
    goal.created_by_parent_id = parent.id
    goal.catalog_tier = PARENT_COURSE_TIER
    db.flush()
    return _course_out(goal, parent.id, started=False)


def delete_parent_draft(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID) -> None:
    """Delete a draft this parent made, that was never published and no child has started."""
    parent = parent_or_404(db, parent_id)
    goal = db.get(KcGoal, course_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="That course was not found.")
    started = bool(_started_course_ids(db, [goal.id]))
    blocked = delete_blocked_reason(goal, parent.id, started=started)
    if blocked == NOT_OWNER:
        raise HTTPException(status_code=403, detail=blocked)
    if blocked:
        raise HTTPException(status_code=409, detail=blocked)
    remove_kc_course(db, goal)


class ParentBuilderIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=4000)
    audience: str = "9-11"
    kind: str = "mastery"
    minutes: int | None = None
    allowed_block_types: list[str] | None = None
    intake: dict | None = None
    step: str = "describe"
    model: str = DEFAULT_BUILDER_MODEL
    describe: dict | None = None


class SimilarCourse(BaseModel):
    id: uuid.UUID
    title: str


class FollowUpAnswer(BaseModel):
    question: str
    answer: str


class CourseStatement(BaseModel):
    code: str
    text: str


class ParentLessonOut(BaseModel):
    id: uuid.UUID
    title: str
    learning_spec: dict = {}


class ParentBuilderOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    audience: str
    kind: str
    minutes: int | None
    allowed_block_types: list[str]
    intake: dict
    step: str
    model: str
    status: Literal["draft", "published"]
    published_at: datetime | None
    lesson_count: int
    updated_at: datetime
    editable: bool
    brief: str = ""
    questions: list[str] = []
    answers: list[FollowUpAnswer] = []
    standards: list[CourseStatement] = []
    standards_source: str = ""
    pipeline_stage: str = "brief"
    describe_message: str = ""
    describe_understood: bool = False
    describe_phase: str = ""
    describe_error: str = ""
    describe_card: dict = {}
    similar: list[SimilarCourse] = []
    show_maker: bool = True
    maker_name: str = ""
    publish_gaps: list[str] = []
    lesson_format: str = "items"
    lessons: list[ParentLessonOut] = []
    maps: list = []
    map_outlines: list = []
    pending_map_outline: dict | None = None


class ParentGoalsIn(BaseModel):
    learning_spec: dict


class ParentMapsIn(BaseModel):
    maps: list


class PublishIn(BaseModel):
    title: str = Field(default="", max_length=240)
    description: str = Field(default="", max_length=4000)
    show_maker: bool = True


class DescribePromptIn(BaseModel):
    message: str = ""
    model: str = DEFAULT_BUILDER_MODEL


class DescribePromptOut(BaseModel):
    model: str
    system_prompt: str
    user_prompt: str
    output_schema: dict


class DescribeResultIn(BaseModel):
    result: dict
    audience: str = "9-11"


class DescribeFailureIn(BaseModel):
    error: str = ""
    understood: bool = False


def normalized_course_title(title: str) -> str:
    """Lower case, punctuation turned into spaces, one space between words."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).split())


def titles_match(left: str, right: str) -> bool:
    """A title match. Equal names match. A shorter name matches when it is a whole phrase inside the other."""
    a = normalized_course_title(left)
    b = normalized_course_title(right)
    if not a or not b:
        return False
    if a == b:
        return True
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) < 8:
        return False
    return f" {short} " in f" {long} "


def similar_published_courses(db: Session, title: str, course_id: uuid.UUID) -> list[SimilarCourse]:
    """Published courses a child could already start, with a matching title. No model call."""
    found: list[SimilarCourse] = []
    goals = db.scalars(select(KcGoal).where(KcGoal.ready.is_(True)).order_by(KcGoal.title))
    for goal in goals:
        if goal.id == course_id or not titles_match(title, goal.title):
            continue
        found.append(SimilarCourse(id=goal.id, title=goal.title))
        if len(found) == 8:
            break
    return found


def parent_safe_error(text: str) -> str:
    """A sentence for a parent. Developer text about env files is never kept. An empty note stays empty."""
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return ""
    if re.search(r"\.env|openai_api_key|openrouter_api_key", cleaned, re.I):
        return "This model could not be used. Please tell the person who runs this site."
    if re.search(r"api[_ ]key|unauthorized|authentication", cleaned, re.I):
        return "This model could not be used. Please tell the person who runs this site."
    if re.search(r"busy|rate limit|\b429\b|timeout|unavailable", cleaned, re.I):
        return "The model is busy right now. You can fill in the form, or try again in a moment."
    if len(cleaned) > 240:
        return "That did not work. You can fill in the form instead."
    return cleaned


def clean_describe(raw: object) -> dict:
    data = raw if isinstance(raw, dict) else {}
    phase = str(data.get("phase") or "")
    if phase not in DESCRIBE_PHASES:
        phase = ""
    card = data.get("card") if isinstance(data.get("card"), dict) else {}
    return {
        "message": str(data.get("message") or "")[:4000],
        "understood": bool(data.get("understood")),
        "phase": phase,
        "error": parent_safe_error(str(data.get("error") or "")) if str(data.get("error") or "").strip() else "",
        "card": {
            "title": " ".join(str(card.get("title") or "").split())[:240],
            "goal": re.sub(r"\s+", " ", str(card.get("goal") or "")).strip()[:4000],
            "audience": str(card.get("audience") or "")[:20],
            "interests": re.sub(r"\s+", " ", str(card.get("interests") or "")).strip()[: INTAKE_TEXT_FIELDS["interests"]],
        },
    }


def _full_shell(goal: KcGoal) -> dict:
    drafting = goal.drafting if isinstance(goal.drafting, dict) else {}
    shell = drafting.get(PARENT_SHELL_KEY)
    shell = shell if isinstance(shell, dict) else {}
    step = shell.get("step") if shell.get("step") in BUILDER_STEPS else "describe"
    model = shell.get("model") if shell.get("model") in BUILDER_MODELS else DEFAULT_BUILDER_MODEL
    return {
        "step": step,
        "model": model,
        "describe": clean_describe(shell.get("describe")),
        "show_maker": True if "show_maker" not in shell else bool(shell.get("show_maker")),
    }


def _shell_payload(step: str, model: str, describe: dict, previous: dict, show_maker: bool | None = None) -> dict:
    """The builder shell. A saved choice to hide the maker name stays until publish changes it."""
    shell = {"step": step, "model": model, "describe": describe}
    if show_maker is None and "show_maker" in previous:
        shell["show_maker"] = bool(previous.get("show_maker"))
    elif show_maker is not None:
        shell["show_maker"] = bool(show_maker)
    return shell


def publish_gaps(db: Session, goal: KcGoal) -> list[str]:
    """Why this course cannot go on the children's list. No model is called."""
    problems = list(readiness_problems(db, goal))
    if goal.lesson_format == "items":
        return problems
    for node in load_targets(db, goal):
        flags = lesson_flags(node.blocks)
        if flags.get("placeholder"):
            problems.append(f"{node.title}: placeholder text")
        if flags.get("stock_passage"):
            problems.append(f"{node.title}: stock passage")
    return problems


def _maker_name(db: Session, goal: KcGoal) -> str:
    if goal.created_by_parent_id is None:
        return ""
    parent = db.get(Parent, goal.created_by_parent_id)
    if parent is None:
        return ""
    return " ".join(parent.name.split())


def _owned_course(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID) -> KcGoal:
    parent_or_404(db, parent_id)
    goal = db.get(KcGoal, course_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="That course was not found.")
    if goal.created_by_parent_id != parent_id:
        raise HTTPException(status_code=403, detail=NOT_OWNER_OPEN)
    from app.block_to_goals import ensure_goals_course

    return ensure_goals_course(db, goal)


def _builder_out(db: Session, goal: KcGoal) -> ParentBuilderOut:
    shell = _full_shell(goal)
    describe = shell["describe"]
    intake = goal.intake if isinstance(goal.intake, dict) else {}
    state = pipeline_out(goal)
    answers = [
        FollowUpAnswer(question=str(item.get("question") or ""), answer=str(item.get("answer") or ""))
        for item in state["answers"]
        if isinstance(item, dict)
    ]
    standards = [
        CourseStatement(code=str(item.get("code") or ""), text=str(item.get("text") or ""))
        for item in state["standards"]
        if isinstance(item, dict)
    ]
    return ParentBuilderOut(
        id=goal.id,
        title=goal.title,
        description=goal.description or "",
        audience=goal.audience,
        kind=goal.kind,
        minutes=goal.minutes,
        allowed_block_types=list(goal.allowed_block_types or []),
        intake=intake,
        step=shell["step"],
        model=shell["model"],
        status="published" if goal.ready else "draft",
        published_at=goal.published_at,
        lesson_count=len(goal.target_kc_ids or []),
        updated_at=goal.updated_at,
        editable=not goal.ready,
        brief=state["brief"],
        questions=[str(item) for item in state["questions"]],
        answers=answers,
        standards=standards,
        standards_source=state["standards_source"],
        pipeline_stage=state["stage"],
        describe_message=describe["message"],
        describe_understood=describe["understood"],
        describe_phase=describe["phase"],
        describe_error=describe["error"],
        describe_card=describe["card"],
        similar=similar_published_courses(db, goal.title, goal.id),
        show_maker=bool(shell["show_maker"]),
        maker_name=_maker_name(db, goal),
        publish_gaps=publish_gaps(db, goal),
        lesson_format=goal.lesson_format or "items",
        lessons=_parent_lessons(db, goal),
        maps=list(getattr(goal, "maps", None) or []),
        map_outlines=__import__("app.map_crop", fromlist=["check_course_outlines"]).check_course_outlines(
            getattr(goal, "map_outlines", None)
        ),
        pending_map_outline=__import__("app.map_crop", fromlist=["check_pending_outline"]).check_pending_outline(
            getattr(goal, "pending_map_outline", None)
        ),
    )


def _parent_lessons(db: Session, goal: KcGoal) -> list[ParentLessonOut]:
    """Lesson outcomes for the review screen. Steering mode stays off this payload."""
    from app.item_spec import editor_spec

    rows: list[ParentLessonOut] = []
    for node in load_targets(db, goal):
        spec = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
        rows.append(
            ParentLessonOut(
                id=node.id,
                title=node.title,
                learning_spec=editor_spec(spec, audience=goal.audience) if spec else {},
            )
        )
    return rows


def save_parent_course_maps(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, body: ParentMapsIn) -> dict:
    from app.course_maps import check_course_maps, map_catalog_problems
    from app.course_outlines import accepted_outline_ids, course_outline_payload

    goal = _owned_course(db, parent_id, course_id)
    if goal.lesson_format != "items":
        raise HTTPException(status_code=422, detail="This course does not store maps.")
    extra = accepted_outline_ids(goal)
    problems = map_catalog_problems(body.maps, extra)
    if problems:
        raise HTTPException(status_code=422, detail=problems[0])
    goal.maps = check_course_maps(body.maps, extra)
    if goal.published_at is not None:
        keep_parent_course_live(db, goal)
    else:
        goal.ready = False
    db.flush()
    return {"maps": list(goal.maps or []), "ready": bool(goal.ready), **course_outline_payload(goal)}


def preview_parent_course_outline(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, region: object) -> dict:
    from app.course_outlines import request_course_outline

    goal = _owned_course(db, parent_id, course_id)
    payload = request_course_outline(goal, region)
    if goal.published_at is None:
        goal.ready = False
    db.flush()
    return payload


def accept_parent_course_outline(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID) -> dict:
    from app.course_outlines import accept_course_outline

    goal = _owned_course(db, parent_id, course_id)
    payload = accept_course_outline(goal)
    if goal.published_at is not None:
        keep_parent_course_live(db, goal)
    db.flush()
    return payload


def discard_parent_course_outline(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID) -> dict:
    from app.course_outlines import discard_course_outline

    goal = _owned_course(db, parent_id, course_id)
    payload = discard_course_outline(goal)
    db.flush()
    return payload


def save_parent_lesson_goals(
    db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, node_id: uuid.UUID, body: ParentGoalsIn
) -> dict:
    """Store a parent's edit of one lesson's outcomes, key items, and depth lines."""
    from app.item_creator import mark_goals_hand_edited
    from app.item_spec import done_rule_of, editor_spec, spec_problems, store_spec

    goal = _owned_course(db, parent_id, course_id)
    if goal.lesson_format != "items":
        raise HTTPException(status_code=422, detail="This course does not use learning goals.")
    node = next((item for item in load_targets(db, goal) if item.id == node_id), None)
    if node is None:
        raise HTTPException(status_code=404, detail="That lesson is not on this course.")
    from app.course_maps import known_map_ids

    spec = store_spec(
        body.learning_spec,
        audience=goal.audience,
        known_map_ids=known_map_ids(getattr(goal, "maps", None)),
    )
    outcomes = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else []
    core = sum(1 for item in outcomes if isinstance(item, dict) and item.get("priority") == "core")
    stretch = sum(1 for item in outcomes if isinstance(item, dict) and item.get("priority") == "stretch")
    if core > 5:
        raise HTTPException(status_code=422, detail="A lesson can have up to five must-have outcomes.")
    if stretch > 2:
        raise HTTPException(status_code=422, detail="A lesson can have up to two extra outcomes.")
    node.learning_spec = spec
    mark_goals_hand_edited(goal, str(node.id))
    if goal.published_at is not None:
        keep_parent_course_live(db, goal)
    else:
        goal.ready = False
    db.flush()
    return {
        "learning_spec": editor_spec(spec, audience=goal.audience) if spec else {},
        "problems": spec_problems(spec, list(goal.outcomes or []), done_rule_of(goal)),
        "ready": bool(goal.ready),
    }


def parent_builder(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID) -> ParentBuilderOut:
    """The saved shell for one course. No model is called."""
    return _builder_out(db, _owned_course(db, parent_id, course_id))


def save_parent_builder(
    db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, body: ParentBuilderIn
) -> ParentBuilderOut:
    """Store the shell. A live course is left as it is. No lesson is written and no model is called."""
    goal = _owned_course(db, parent_id, course_id)
    if goal.ready:
        raise HTTPException(status_code=409, detail=LIVE_COURSE)
    title = " ".join(body.title.split())
    if not title:
        raise HTTPException(status_code=422, detail="Name the course.")
    if body.step not in BUILDER_STEPS:
        raise HTTPException(status_code=422, detail="Step is describe, shape, outline, build, or review.")
    if body.model not in BUILDER_MODELS:
        raise HTTPException(status_code=422, detail="Pick a model from the menu.")
    fields: dict = {
        "title": title,
        "description": body.description,
        "audience": body.audience,
        "kind": body.kind,
        "minutes": body.minutes,
    }
    if body.intake is not None:
        raw_count = body.intake.get("component_count")
        if type(raw_count) is int and raw_count > PARENT_LESSON_CAP:
            raise HTTPException(status_code=422, detail="A parent course can have up to 25 lessons.")
        fields["intake"] = body.intake
    if body.allowed_block_types is not None:
        fields["allowed_block_types"] = body.allowed_block_types
    before_drafting = dict(goal.drafting) if isinstance(goal.drafting, dict) else {}
    before_brief = goal.brief or ""
    before_blueprint = dict(goal.blueprint) if isinstance(goal.blueprint, dict) else {}
    before_standards = goal.standards
    update_course(db, goal, fields)
    # Saving the form must not throw away a brief the parent already has.
    if before_brief and not (goal.brief or ""):
        goal.brief = before_brief
    if before_blueprint and not (goal.blueprint if isinstance(goal.blueprint, dict) else {}):
        goal.blueprint = before_blueprint
    if before_standards and not goal.standards:
        goal.standards = before_standards
    drafting = dict(goal.drafting) if isinstance(goal.drafting, dict) else {}
    if not drafting and before_drafting:
        drafting = {key: value for key, value in before_drafting.items()}
    previous = drafting.get(PARENT_SHELL_KEY)
    previous = previous if isinstance(previous, dict) else {}
    if not previous and isinstance(before_drafting.get(PARENT_SHELL_KEY), dict):
        previous = dict(before_drafting[PARENT_SHELL_KEY])
    describe = clean_describe(body.describe) if body.describe is not None else clean_describe(previous.get("describe"))
    drafting[PARENT_SHELL_KEY] = _shell_payload(body.step, body.model, describe, previous)
    goal.drafting = drafting
    goal.updated_at = datetime.now(timezone.utc)
    db.flush()
    return _builder_out(db, goal)


def clean_read_request(result: object) -> dict:
    """The course name, the goal, and any examples. Raises 422 when the reply cannot be used."""
    if not isinstance(result, dict):
        raise HTTPException(status_code=422, detail="The model reply could not be read.")
    title = " ".join(str(result.get("title") or "").split())
    goal = re.sub(r"\s+", " ", str(result.get("goal") or "")).strip()
    interests = re.sub(r"\s+", " ", str(result.get("interests") or "")).strip()
    if not title:
        raise HTTPException(status_code=422, detail="Name the course from what the parent wrote.")
    if not goal:
        raise HTTPException(status_code=422, detail="Say what the child will be able to do by the end.")
    return {
        "title": title[:240],
        "goal": goal[:4000],
        "interests": interests[: INTAKE_TEXT_FIELDS["interests"]],
    }


def read_request_prompt(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, body: DescribePromptIn) -> DescribePromptOut:
    """Save the parent's message and return the prompt. No model is called."""
    goal = _owned_course(db, parent_id, course_id)
    if goal.ready:
        raise HTTPException(status_code=409, detail=LIVE_COURSE)
    message = re.sub(r"\s+", " ", body.message or "").strip()
    if not message:
        raise HTTPException(status_code=422, detail="Say what your child should learn.")
    if body.model not in BUILDER_MODELS:
        raise HTTPException(status_code=422, detail="Pick a model from the menu.")
    previous = _full_shell(goal)
    drafting = dict(goal.drafting) if isinstance(goal.drafting, dict) else {}
    drafting["questions"] = []
    drafting["answers"] = []
    drafting[PARENT_SHELL_KEY] = _shell_payload(
        previous["step"],
        body.model,
        {
            "message": message[:4000],
            "understood": False,
            "phase": "reading",
            "error": "",
            "card": {},
        },
        previous,
        previous["show_maker"],
    )
    goal.drafting = drafting
    goal.brief = ""
    goal.blueprint = {}
    goal.updated_at = datetime.now(timezone.utc)
    db.flush()
    return DescribePromptOut(
        model=body.model,
        system_prompt=READ_REQUEST_RULES,
        user_prompt=message[:4000],
        output_schema=READ_REQUEST_SCHEMA,
    )


def store_read_request(
    db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, body: DescribeResultIn
) -> ParentBuilderOut:
    """Store the name, the goal, and the examples. The age band is the one the page already chose."""
    goal = _owned_course(db, parent_id, course_id)
    if goal.ready:
        raise HTTPException(status_code=409, detail=LIVE_COURSE)
    if body.audience not in AUDIENCES:
        raise HTTPException(status_code=422, detail="Ages are 6-8, 9-11, 12-14, 15-17, or 18+.")
    cleaned = clean_read_request(body.result)
    previous = _full_shell(goal)
    intake = dict(goal.intake) if isinstance(goal.intake, dict) else {}
    intake["interests"] = cleaned["interests"]
    update_course(
        db,
        goal,
        {
            "title": cleaned["title"],
            "description": cleaned["goal"],
            "audience": body.audience,
            "intake": intake,
        },
    )
    goal.brief = ""
    goal.blueprint = {}
    message = previous["describe"]["message"]
    goal.drafting = {
        PARENT_SHELL_KEY: _shell_payload(
            previous["step"],
            previous["model"],
            {
                "message": message,
                "understood": True,
                "phase": "briefing",
                "error": "",
                "card": {
                    "title": cleaned["title"],
                    "goal": cleaned["goal"],
                    "audience": body.audience,
                    "interests": cleaned["interests"],
                },
            },
            previous,
            previous["show_maker"],
        )
    }
    goal.updated_at = datetime.now(timezone.utc)
    db.flush()
    return _builder_out(db, goal)


def mark_describe_failure(
    db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, body: DescribeFailureIn
) -> ParentBuilderOut:
    """The read or the brief failed. The form stays usable. No model is called."""
    goal = _owned_course(db, parent_id, course_id)
    if goal.ready:
        raise HTTPException(status_code=409, detail=LIVE_COURSE)
    previous = _full_shell(goal)
    describe = dict(previous["describe"])
    describe["phase"] = "form"
    describe["error"] = parent_safe_error(body.error)
    describe["understood"] = bool(body.understood)
    drafting = dict(goal.drafting) if isinstance(goal.drafting, dict) else {}
    drafting[PARENT_SHELL_KEY] = _shell_payload(
        previous["step"], previous["model"], describe, previous, previous["show_maker"]
    )
    goal.drafting = drafting
    goal.updated_at = datetime.now(timezone.utc)
    db.flush()
    return _builder_out(db, goal)


def keep_parent_course_live(db: Session, goal: KcGoal) -> bool:
    """An edit of a published parent course is published again in the same save.

    A course that has never been published stays a draft. A course that no longer
    passes the checks comes off the children's list until the parent publishes it again.
    """
    if goal.created_by_parent_id is None or goal.published_at is None:
        return False
    goal.catalog_tier = PARENT_COURSE_TIER
    if publish_gaps(db, goal):
        goal.ready = False
        return False
    goal.ready = True
    return True


def publish_parent_course(
    db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, body: PublishIn
) -> ParentBuilderOut:
    """Put this course on every child's list. The same call publishes it again after an edit."""
    parent = parent_or_404(db, parent_id)
    goal = _owned_course(db, parent_id, course_id)
    title = " ".join(body.title.split())
    if not title:
        raise HTTPException(status_code=422, detail="Name the course.")
    description = re.sub(r"\s+", " ", body.description or "").strip()
    goal.title = title
    goal.description = description
    goal.created_by_parent_id = parent.id
    goal.catalog_tier = PARENT_COURSE_TIER
    previous = _full_shell(goal)
    drafting = dict(goal.drafting) if isinstance(goal.drafting, dict) else {}
    drafting[PARENT_SHELL_KEY] = _shell_payload(
        previous["step"], previous["model"], previous["describe"], previous, body.show_maker
    )
    goal.drafting = drafting
    gaps = publish_gaps(db, goal)
    if gaps:
        raise HTTPException(status_code=422, detail=gaps)
    now = datetime.now(timezone.utc)
    goal.ready = True
    goal.updated_at = now
    if goal.published_at is None:
        goal.published_at = now
    db.flush()
    return _builder_out(db, goal)
