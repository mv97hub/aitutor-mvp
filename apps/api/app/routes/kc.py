"""Knowledge-component studio and kid tutor. Catalog and kid chat stay on their own routes."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.harness import refresh_harness_session_cost
from app.kc import (
    _course_or_404,
    _node_or_404,
    _student_or_404,
    add_component,
    append_kc_model_prompt,
    apply_component,
    apply_decision,
    claim_speech_opening,
    commit_speech_opening,
    course_of_node,
    course_out,
    create_course,
    creator_prompt_for,
    creator_thread,
    delete_kc_course,
    disable_course,
    delete_node,
    kc_chat_detail,
    kc_chat_summaries,
    kc_prompt_out,
    list_tester_notes,
    save_tester_note,
    mark_node_complete,
    mark_ready,
    goals_check,
    goals_draft_state,
    readiness_groups,
    network,
    node_out,
    note_component_saved,
    bind_course_tutor,
    course_tutor_choice,
    learner_roster,
    open_session,
    progress,
    start_course,
    prompt_for,
    push_course,
    record_ai_push,
    record_speech,
    rename_component,
    reorder_course,
    restart_course,
    session_out,
    structure,
    turn,
    tutor_courses,
    tutor_variables,
    update_course,
)
from app.kc_course_draft import (
    answer_follow_ups,
    apply_chat,
    course_chat_prompt,
    delete_unit,
    preview_chat,
    pipeline_out,
    reset_pipeline,
    save_blueprint,
    save_statements,
    accept_parent_build_lesson,
    active_parent_builds,
    build_state,
    finish_parent_build,
    mark_parent_build,
    parent_build_view,
    park_parent_build,
    resume_parent_build,
    start_parent_build,
    stop_parent_build,
    keep_stage_part,
    allow_activity_type,
    apply_refine,
    preview_refine,
    refine_prompt,
    refine_state,
    save_lesson_activities,
    set_lesson_type,
    store_lesson,
    store_stage,
    stage_prompt,
)
from app.kc_course_io import (
    export_course,
    external_course_prompt,
    import_into_course,
    import_new_course,
    preview_document,
)
from app.kc_placement import (
    answer_placement_probe,
    answer_unit_jump_probe,
    placement_summary,
    skip_placement,
    start_placement,
    start_unit_jump_placement,
    submit_warmup_check,
)
from app.schemas import (
    KcChatDetail,
    KcChatSummary,
    ModelPromptIn,
    ModelPromptOut,
    TesterNoteIn,
    TesterNoteOut,
    TokenUsageIn,
    TokenUsageTurn,
)
from app.token_usage import record_token_usage, usage_out, usage_report

router = APIRouter()


class CourseIn(BaseModel):
    title: str
    description: str = ""
    audience: str = "9-11"
    kind: str = "mastery"
    minutes: int | None = None
    code: str | None = None
    intake: dict | None = None
    lesson_format: str = "items"


class CoursePatch(BaseModel):
    title: str | None = None
    description: str | None = None
    audience: str | None = None
    kind: str | None = None
    minutes: int | None = None
    intake: dict | None = None


class DraftIn(BaseModel):
    message: str = ""
    model: str = ""


class StagePromptIn(BaseModel):
    model: str = ""
    unit: int | None = None


class StageResultIn(BaseModel):
    result: dict
    unit: int | None = None


class StagePartIn(BaseModel):
    index: int = Field(ge=0, le=100)
    result: dict


class BlueprintIn(BaseModel):
    blueprint: dict
    approve: bool = False


class StatementsIn(BaseModel):
    statements: list[dict | str] = Field(default_factory=list)
    confirm: bool = False


class AnswersIn(BaseModel):
    answers: list[dict] = Field(default_factory=list)
    skip: bool = False


class ChatPromptIn(BaseModel):
    model: str = ""
    messages: list[dict] = Field(default_factory=list)


class ChatApplyIn(BaseModel):
    proposal: dict
    outline_only: bool = False


class CourseFileIn(BaseModel):
    document: dict
    mode: str = "replace"


class ExternalPromptIn(BaseModel):
    title: str = ""
    grade: str = ""
    audience: str = ""
    curriculum: str = ""
    block_notes: str = ""


def _course_file(exc: ValueError) -> HTTPException:
    return HTTPException(status_code=422, detail=str(exc))


class ModelTurnIn(BaseModel):
    message: str
    discussion: str = ""
    draft: dict


class PushCourseIn(BaseModel):
    components: list[dict]


class ParentBuildIn(BaseModel):
    model: str = ""


class ParentBuildStopIn(BaseModel):
    note: str = ""
    failed_unit: int | None = None


class ParentBuildMarkIn(BaseModel):
    step: str = ""
    unit: int | None = None
    writing: list[str] = []


class ParentBuildLessonIn(BaseModel):
    node_id: str = ""
    result: dict


class AddComponentIn(BaseModel):
    title: str


class ReorderIn(BaseModel):
    ids: list[str]


class RenameIn(BaseModel):
    title: str


class DeleteIn(BaseModel):
    password: str = ""


class ComponentIn(BaseModel):
    title: str | None = None
    description: str | None = None
    outline: str | None = None
    topics: list | None = None
    blocks: list[dict] = Field(default_factory=list)
    mastery_spec: dict | None = None
    kc_type: str | None = None
    type_fields: dict = Field(default_factory=dict)
    core_truth: str = ""
    rubric: list[str] | None = None
    misconceptions: list[dict] = Field(default_factory=list)
    prerequisite_codes: list[str] = Field(default_factory=list)
    encompasses_codes: list[str] = Field(default_factory=list)


class OpenSessionIn(BaseModel):
    student_id: uuid.UUID
    course_id: uuid.UUID
    kc_id: uuid.UUID
    tutor_profile_id: str | int | None = None
    fast_open: bool = False


class StartLearningIn(BaseModel):
    student_id: uuid.UUID
    course_id: uuid.UUID
    kc_id: uuid.UUID | None = None
    tutor_profile_id: str | int | None = None


class BindCourseTutorIn(BaseModel):
    student_id: uuid.UUID
    tutor_profile_id: str | int


class RestartCourseIn(BaseModel):
    student_id: uuid.UUID


class PlacementStudentIn(BaseModel):
    student_id: uuid.UUID


class PlacementAnswerIn(BaseModel):
    student_id: uuid.UUID
    kc_id: uuid.UUID
    choice_id: str | None = None
    answer: str = ""
    unsure: bool = False


class WarmupSubmitIn(BaseModel):
    student_id: uuid.UUID
    choice_id: str | None = None
    answer: str = ""


class TurnIn(BaseModel):
    answer: str
    turn_id: str | None = None
    revision: int | None = None
    intent: str | None = None
    item_id: str | None = None
    depth: str | None = None
    check_id: str | None = None
    choice_index: int | None = None
    sureness: str | None = None


class TurnLogIn(BaseModel):
    system_prompt: str = ""
    log_messages: list | None = None
    messages: list | None = None
    model: str = ""
    message_id: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_tokens: int | None = None
    log_decision: dict | None = None


class DecisionIn(TurnLogIn):
    reply: str
    decision: str
    substep_passed: bool = False
    block_complete: bool = False
    generated_mcq: dict | None = None
    rubric_met: list[str] = Field(default_factory=list)
    misconception: str | None = None
    hint_tier: str = "nudge"
    help_requested: bool = False
    off_course: bool = False
    ready_to_move_on: bool = False
    affect: str = "engaged"
    confidence: str = "ok"
    score_justification: str = ""
    what_was_strong: str = ""
    what_to_work_on: str = ""
    justification: str = ""
    strong: str = ""
    work_on: str = ""
    safety_flag: str = "none"
    reply_unreadable: bool = False
    turn_id: str | None = None
    item_decision: dict | None = None
    prior_dropped_check_reason: str | None = None
    prior_dropped_check_question: str | None = None


class SpeechIn(TurnLogIn):
    content: str = ""
    generated_mcq: dict | None = None
    safety_flag: str = "none"
    turn_id: str | None = None
    revision: int | None = None
    phase: str = ""
    item_decision: dict | None = None
    reply: str = ""


@router.get("/kc/courses")
def list_courses(db: Session = Depends(get_db)) -> list[dict]:
    from sqlalchemy import select

    from app.models import KcGoal

    goals = db.scalars(select(KcGoal).order_by(KcGoal.title))
    return [course_out(db, goal) for goal in goals]


@router.post("/kc/courses")
def post_course(body: CourseIn, db: Session = Depends(get_db)) -> dict:
    if body.lesson_format != "items":
        raise HTTPException(status_code=422, detail="New courses use learning goals.")
    goal = create_course(
        db,
        title=body.title,
        description=body.description,
        audience=body.audience,
        kind=body.kind,
        minutes=body.minutes,
        code=body.code,
        intake=body.intake,
        lesson_format=body.lesson_format,
    )
    return course_out(db, goal)


@router.post("/kc/courses/import-preview")
def post_import_preview(body: CourseFileIn) -> dict:
    try:
        return preview_document(body.document)
    except ValueError as exc:
        raise _course_file(exc) from exc


@router.post("/kc/courses/external-prompt")
def post_external_prompt(body: ExternalPromptIn) -> dict:
    return {
        "prompt": external_course_prompt(
            title=body.title,
            grade=body.grade,
            audience=body.audience,
            curriculum=body.curriculum,
            block_notes=body.block_notes,
        )
    }


@router.post("/kc/courses/import")
def post_course_import(body: CourseFileIn, db: Session = Depends(get_db)) -> dict:
    try:
        goal = import_new_course(db, body.document)
    except ValueError as exc:
        raise _course_file(exc) from exc
    return course_out(db, goal)


@router.get("/kc/courses/{course_id}")
def get_course(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return course_out(db, _course_or_404(db, course_id))


class SteeringIn(BaseModel):
    steering_mode: str = ""


class OutcomesIn(BaseModel):
    outcomes: list


class LearningSpecIn(BaseModel):
    learning_spec: dict


class VideoLinksIn(BaseModel):
    video_links: list = []


@router.put("/kc/courses/{course_id}/steering")
def put_course_steering(course_id: uuid.UUID, body: SteeringIn, db: Session = Depends(get_db)) -> dict:
    from app.item_spec import BUILT_STEERING_MODES, STEERING_MODES

    goal = _course_or_404(db, course_id)
    mode = str(body.steering_mode or "").strip()
    if goal.lesson_format != "items":
        raise HTTPException(status_code=422, detail="Block lessons do not use a steering mode.")
    if mode not in STEERING_MODES:
        raise HTTPException(status_code=422, detail="That steering mode is not known.")
    if mode not in BUILT_STEERING_MODES:
        raise HTTPException(status_code=422, detail="That steering mode is not built yet.")
    goal.steering_mode = mode
    db.flush()
    return course_out(db, goal)


class MapsIn(BaseModel):
    maps: list


class RegionIn(BaseModel):
    region: str = ""


@router.put("/kc/courses/{course_id}/maps")
def put_course_maps(course_id: uuid.UUID, body: MapsIn, db: Session = Depends(get_db)) -> dict:
    from app.course_maps import check_course_maps, map_catalog_problems
    from app.course_outlines import accepted_outline_ids

    goal = _course_or_404(db, course_id)
    if goal.lesson_format != "items":
        raise HTTPException(status_code=422, detail="A blocks course does not store maps.")
    extra = accepted_outline_ids(goal)
    problems = map_catalog_problems(body.maps, extra)
    if problems:
        raise HTTPException(status_code=422, detail=problems[0])
    goal.maps = check_course_maps(body.maps, extra)
    goal.ready = False
    db.flush()
    return course_out(db, goal)


@router.post("/kc/courses/{course_id}/map-outlines/preview")
def preview_course_outline(course_id: uuid.UUID, body: RegionIn, db: Session = Depends(get_db)) -> dict:
    from app.course_outlines import request_course_outline

    goal = _course_or_404(db, course_id)
    payload = request_course_outline(goal, body.region)
    db.flush()
    return {**course_out(db, goal), **payload}


@router.post("/kc/courses/{course_id}/map-outlines/accept")
def accept_course_map_outline(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    from app.course_outlines import accept_course_outline

    goal = _course_or_404(db, course_id)
    payload = accept_course_outline(goal)
    db.flush()
    return {**course_out(db, goal), **payload}


@router.post("/kc/courses/{course_id}/map-outlines/discard")
def discard_course_map_outline(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    from app.course_outlines import discard_course_outline

    goal = _course_or_404(db, course_id)
    payload = discard_course_outline(goal)
    db.flush()
    return {**course_out(db, goal), **payload}


@router.put("/kc/courses/{course_id}/outcomes")
def put_course_outcomes(course_id: uuid.UUID, body: OutcomesIn, db: Session = Depends(get_db)) -> dict:
    from app.item_spec import clean_outcomes

    goal = _course_or_404(db, course_id)
    if goal.lesson_format != "items":
        raise HTTPException(status_code=422, detail="A blocks course does not store learning outcomes.")
    try:
        cleaned = clean_outcomes(body.outcomes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    goal.outcomes = cleaned
    goal.ready = False
    db.flush()
    return course_out(db, goal)


@router.put("/kc/nodes/{node_id}/learning-spec")
def put_learning_spec(node_id: uuid.UUID, body: LearningSpecIn, db: Session = Depends(get_db)) -> dict:
    from app.item_spec import done_rule_of, editor_spec, spec_problems, store_spec
    from app.kc import course_of_node

    node = _node_or_404(db, node_id)
    goal, _ordered = course_of_node(db, node)
    if goal.lesson_format != "items":
        raise HTTPException(status_code=422, detail="This lesson does not use learning goals.")
    from app.course_maps import known_map_ids

    spec = store_spec(body.learning_spec, audience=goal.audience, known_map_ids=known_map_ids(getattr(goal, "maps", None)))
    node.learning_spec = spec
    from app.item_creator import mark_goals_hand_edited

    mark_goals_hand_edited(goal, str(node.id))
    goal.ready = False
    db.flush()
    return {
        "learning_spec": editor_spec(spec, audience=goal.audience),
        "problems": spec_problems(spec, list(goal.outcomes or []), done_rule_of(goal)),
    }


@router.put("/kc/nodes/{node_id}/video-links")
def put_video_links(node_id: uuid.UUID, body: VideoLinksIn, db: Session = Depends(get_db)) -> dict:
    from app.kc import course_of_node
    from app.video_links import clean_video_links

    node = _node_or_404(db, node_id)
    goal, _ordered = course_of_node(db, node)
    try:
        links = clean_video_links(body.video_links)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    node.video_links = links
    goal.ready = False
    db.flush()
    return {"video_links": links, "ready": False}


@router.patch("/kc/courses/{course_id}")
def patch_course(course_id: uuid.UUID, body: CoursePatch, db: Session = Depends(get_db)) -> dict:
    goal = _course_or_404(db, course_id)
    fields = body.model_dump(exclude_unset=True)
    return course_out(db, update_course(db, goal, fields))


@router.get("/kc/courses/{course_id}/pipeline")
def get_course_pipeline(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return pipeline_out(_course_or_404(db, course_id))


@router.delete("/kc/courses/{course_id}/pipeline")
def delete_course_pipeline(
    course_id: uuid.UUID, components: bool = False, db: Session = Depends(get_db)
) -> dict:
    return reset_pipeline(db, _course_or_404(db, course_id), clear_components=components)


@router.delete("/kc/courses/{course_id}/units/{unit_index}")
def delete_course_unit(course_id: uuid.UUID, unit_index: int, db: Session = Depends(get_db)) -> dict:
    return delete_unit(db, _course_or_404(db, course_id), unit_index)


@router.get("/kc/courses/{course_id}/export")
def get_course_export(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return export_course(db, _course_or_404(db, course_id))


@router.post("/kc/courses/{course_id}/import")
def post_course_file(course_id: uuid.UUID, body: CourseFileIn, db: Session = Depends(get_db)) -> dict:
    try:
        goal = import_into_course(db, _course_or_404(db, course_id), body.document, body.mode)
    except ValueError as exc:
        raise _course_file(exc) from exc
    return course_out(db, goal)


@router.post("/kc/courses/{course_id}/chat/prompt")
def post_course_chat_prompt(course_id: uuid.UUID, body: ChatPromptIn, db: Session = Depends(get_db)) -> dict:
    return course_chat_prompt(db, _course_or_404(db, course_id), body.model, body.messages)


@router.post("/kc/courses/{course_id}/chat/preview")
def post_course_chat_preview(course_id: uuid.UUID, body: ChatApplyIn, db: Session = Depends(get_db)) -> dict:
    return preview_chat(db, _course_or_404(db, course_id), body.proposal)


@router.post("/kc/courses/{course_id}/chat/apply")
def post_course_chat_apply(course_id: uuid.UUID, body: ChatApplyIn, db: Session = Depends(get_db)) -> dict:
    return apply_chat(db, _course_or_404(db, course_id), body.proposal, outline_only=body.outline_only)


@router.post("/kc/courses/{course_id}/pipeline/answers")
def post_pipeline_answers(course_id: uuid.UUID, body: AnswersIn, db: Session = Depends(get_db)) -> dict:
    return answer_follow_ups(db, _course_or_404(db, course_id), body.answers, body.skip)


@router.put("/kc/courses/{course_id}/pipeline/blueprint")
def put_pipeline_blueprint(course_id: uuid.UUID, body: BlueprintIn, db: Session = Depends(get_db)) -> dict:
    return save_blueprint(db, _course_or_404(db, course_id), body.blueprint, body.approve)


@router.put("/kc/courses/{course_id}/pipeline/standards")
def put_pipeline_standards(course_id: uuid.UUID, body: StatementsIn, db: Session = Depends(get_db)) -> dict:
    return save_statements(db, _course_or_404(db, course_id), body.statements, body.confirm)


@router.post("/kc/courses/{course_id}/pipeline/{stage}/prompt")
def post_pipeline_prompt(
    course_id: uuid.UUID, stage: str, body: StagePromptIn, db: Session = Depends(get_db)
) -> dict:
    return stage_prompt(db, _course_or_404(db, course_id), stage, body.model, body.unit)


@router.post("/kc/courses/{course_id}/pipeline/{stage}")
def post_pipeline_stage(
    course_id: uuid.UUID, stage: str, body: StageResultIn, db: Session = Depends(get_db)
) -> dict:
    return store_stage(db, _course_or_404(db, course_id), stage, body.result, body.unit)


@router.post("/kc/courses/{course_id}/pipeline/{stage}/part")
def post_pipeline_part(
    course_id: uuid.UUID, stage: str, body: StagePartIn, db: Session = Depends(get_db)
) -> dict:
    return keep_stage_part(db, _course_or_404(db, course_id), stage, body.index, body.result)


@router.get("/kc/courses/{course_id}/build")
def get_course_build(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return build_state(db, _course_or_404(db, course_id))


@router.get("/kc/parent-builds")
def get_parent_builds(db: Session = Depends(get_db)) -> dict:
    return active_parent_builds(db)


@router.get("/kc/courses/{course_id}/parent-build")
def get_parent_build(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return parent_build_view(db, _course_or_404(db, course_id))


@router.post("/kc/courses/{course_id}/parent-build")
def post_parent_build(course_id: uuid.UUID, body: ParentBuildIn, db: Session = Depends(get_db)) -> dict:
    return start_parent_build(db, _course_or_404(db, course_id), body.model)


@router.post("/kc/courses/{course_id}/parent-build/resume")
def post_parent_build_resume(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return resume_parent_build(db, _course_or_404(db, course_id))


@router.post("/kc/courses/{course_id}/parent-build/stop")
def post_parent_build_stop(
    course_id: uuid.UUID, body: ParentBuildStopIn, db: Session = Depends(get_db)
) -> dict:
    return stop_parent_build(db, _course_or_404(db, course_id), body.note, body.failed_unit)


@router.post("/kc/courses/{course_id}/parent-build/park")
def post_parent_build_park(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return park_parent_build(db, _course_or_404(db, course_id))


@router.post("/kc/courses/{course_id}/parent-build/progress")
def post_parent_build_progress(
    course_id: uuid.UUID, body: ParentBuildMarkIn, db: Session = Depends(get_db)
) -> dict:
    return mark_parent_build(db, _course_or_404(db, course_id), body.step, body.unit, body.writing)


@router.post("/kc/courses/{course_id}/parent-build/finish")
def post_parent_build_finish(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return finish_parent_build(db, _course_or_404(db, course_id))


@router.post("/kc/courses/{course_id}/parent-build/lesson")
def post_parent_build_lesson(
    course_id: uuid.UUID, body: ParentBuildLessonIn, db: Session = Depends(get_db)
) -> dict:
    return accept_parent_build_lesson(db, _course_or_404(db, course_id), body.node_id, body.result)


@router.post("/kc/courses/{course_id}/push")
def post_course_push(course_id: uuid.UUID, body: PushCourseIn, db: Session = Depends(get_db)) -> dict:
    goal = _course_or_404(db, course_id)
    return course_out(db, push_course(db, goal, body.components))


@router.post("/kc/courses/{course_id}/components")
def post_component(course_id: uuid.UUID, body: AddComponentIn, db: Session = Depends(get_db)) -> dict:
    goal = _course_or_404(db, course_id)
    add_component(db, goal, body.title)
    return course_out(db, goal)


@router.post("/kc/courses/{course_id}/reorder")
def post_reorder(course_id: uuid.UUID, body: ReorderIn, db: Session = Depends(get_db)) -> dict:
    goal = _course_or_404(db, course_id)
    return course_out(db, reorder_course(db, goal, body.ids))


@router.get("/kc/courses/{course_id}/structure")
def get_structure(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return structure(db, _course_or_404(db, course_id))


@router.get("/kc/courses/{course_id}/network")
def get_network(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return network(db, _course_or_404(db, course_id))


@router.post("/kc/courses/{course_id}/delete")
def post_course_delete(course_id: uuid.UUID, body: DeleteIn, db: Session = Depends(get_db)) -> dict:
    delete_kc_course(db, _course_or_404(db, course_id), body.password)
    return {"deleted": True}


@router.post("/kc/courses/{course_id}/ready")
def post_ready(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    goal = _course_or_404(db, course_id)
    return course_out(db, mark_ready(db, goal))


@router.post("/kc/courses/{course_id}/disable")
def post_disable(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    goal = _course_or_404(db, course_id)
    return course_out(db, disable_course(db, goal))


@router.get("/kc/courses/{course_id}/readiness")
def get_course_readiness(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return readiness_groups(db, _course_or_404(db, course_id))


@router.get("/kc/courses/{course_id}/goals-draft")
def get_goals_draft(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return goals_draft_state(db, _course_or_404(db, course_id))


@router.get("/kc/nodes/{node_id}")
def get_node(node_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return node_out(db, _node_or_404(db, node_id))


@router.get("/kc/nodes/{node_id}/goals-check")
def get_goals_check(node_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return goals_check(db, _node_or_404(db, node_id))


@router.put("/kc/nodes/{node_id}")
def put_node(node_id: uuid.UUID, body: ComponentIn, db: Session = Depends(get_db)) -> dict:
    node = apply_component(db, _node_or_404(db, node_id), body.model_dump())
    return node_out(db, node)


@router.patch("/kc/nodes/{node_id}")
def patch_node(node_id: uuid.UUID, body: RenameIn, db: Session = Depends(get_db)) -> dict:
    node = rename_component(db, _node_or_404(db, node_id), body.title)
    return node_out(db, node)


@router.post("/kc/nodes/{node_id}/complete")
def post_node_complete(node_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    node = mark_node_complete(db, _node_or_404(db, node_id))
    return node_out(db, node)


@router.get("/kc/nodes/{node_id}/thread")
def get_node_thread(node_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return creator_thread(db, _node_or_404(db, node_id))


@router.post("/kc/nodes/{node_id}/creator-prompt")
def post_creator_prompt(node_id: uuid.UUID, body: DraftIn, db: Session = Depends(get_db)) -> dict:
    return creator_prompt_for(
        db,
        _node_or_404(db, node_id),
        body.message,
        body.model,
    )


@router.post("/kc/nodes/{node_id}/model-turn")
def post_model_turn(node_id: uuid.UUID, body: ModelTurnIn, db: Session = Depends(get_db)) -> dict:
    raise HTTPException(status_code=422, detail="This lesson uses learning goals.")


class LessonIn(BaseModel):
    result: dict


@router.post("/kc/nodes/{node_id}/lesson")
def post_node_lesson(node_id: uuid.UUID, body: LessonIn, db: Session = Depends(get_db)) -> dict:
    return store_lesson(db, _node_or_404(db, node_id), body.result)


class ActivitiesIn(BaseModel):
    blocks: list


class LessonTypeIn(BaseModel):
    archetype: str = ""


@router.put("/kc/nodes/{node_id}/activities")
def put_node_activities(node_id: uuid.UUID, body: ActivitiesIn, db: Session = Depends(get_db)) -> dict:
    return save_lesson_activities(db, _node_or_404(db, node_id), body.blocks)


@router.post("/kc/nodes/{node_id}/lesson-type")
def post_node_lesson_type(node_id: uuid.UUID, body: LessonTypeIn, db: Session = Depends(get_db)) -> dict:
    return set_lesson_type(db, _node_or_404(db, node_id), body.archetype)


class RefinePromptIn(BaseModel):
    scope: str = "lesson"
    node_id: str = ""
    message: str = ""
    model: str = ""


class RefinePreviewIn(BaseModel):
    scope: str = "lesson"
    node_id: str = ""
    message: str = ""
    proposal: dict


class RefineApplyIn(BaseModel):
    blocks: list


class AllowTypeIn(BaseModel):
    type: str = ""


@router.get("/kc/courses/{course_id}/refine")
def get_course_refine(course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return refine_state(_course_or_404(db, course_id))


@router.post("/kc/courses/{course_id}/refine/prompt")
def post_course_refine_prompt(course_id: uuid.UUID, body: RefinePromptIn, db: Session = Depends(get_db)) -> dict:
    return refine_prompt(db, _course_or_404(db, course_id), body.scope, body.node_id, body.message, body.model)


@router.post("/kc/courses/{course_id}/refine/preview")
def post_course_refine_preview(course_id: uuid.UUID, body: RefinePreviewIn, db: Session = Depends(get_db)) -> dict:
    return preview_refine(db, _course_or_404(db, course_id), body.scope, body.node_id, body.message, body.proposal)


@router.post("/kc/courses/{course_id}/refine/allow")
def post_course_refine_allow(course_id: uuid.UUID, body: AllowTypeIn, db: Session = Depends(get_db)) -> dict:
    return allow_activity_type(db, _course_or_404(db, course_id), body.type)


@router.post("/kc/nodes/{node_id}/refine")
def post_node_refine(node_id: uuid.UUID, body: RefineApplyIn, db: Session = Depends(get_db)) -> dict:
    return apply_refine(db, _node_or_404(db, node_id), body.blocks)


@router.post("/kc/nodes/{node_id}/push")
def post_node_push(node_id: uuid.UUID, body: ComponentIn, db: Session = Depends(get_db)) -> dict:
    node = apply_component(db, _node_or_404(db, node_id), body.model_dump())
    note_component_saved(db, node)
    record_ai_push(db, node)
    return node_out(db, node)


@router.delete("/kc/nodes/{node_id}")
def remove_node(node_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    delete_node(db, _node_or_404(db, node_id))
    return {"ok": True}


@router.get("/kc/tutor/courses")
def get_tutor_courses(
    student_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
) -> list[dict]:
    return tutor_courses(db, student_id=student_id)


@router.get("/kc/tutor/learners")
def get_learners(db: Session = Depends(get_db)) -> list[dict]:
    return learner_roster(db)


@router.post("/kc/tutor/start")
def post_tutor_start(body: StartLearningIn, db: Session = Depends(get_db)) -> dict:
    student = _student_or_404(db, body.student_id)
    goal = _course_or_404(db, body.course_id)
    session = start_course(
        db,
        student,
        goal,
        tutor_profile_id=body.tutor_profile_id,
        kc_id=body.kc_id,
    )
    out = session_out(db, session)
    prog = progress(db, goal, student)
    out["stars"] = prog["stars"]
    out["course_stars"] = prog["stars"]
    return out


@router.post("/kc/tutor/courses/{course_id}/tutor")
def post_course_tutor(
    course_id: uuid.UUID,
    body: BindCourseTutorIn,
    db: Session = Depends(get_db),
) -> dict:
    student = _student_or_404(db, body.student_id)
    goal = _course_or_404(db, course_id)
    bind_course_tutor(db, student, goal, body.tutor_profile_id, update_preferred=True)
    return course_tutor_choice(db, student, goal.id)


@router.get("/kc/tutor/courses/{course_id}")
def get_tutor_course(
    course_id: uuid.UUID,
    student_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    return progress(db, _course_or_404(db, course_id), _student_or_404(db, student_id))


@router.post("/kc/tutor/courses/{course_id}/restart")
def post_tutor_restart(
    course_id: uuid.UUID,
    body: RestartCourseIn,
    db: Session = Depends(get_db),
) -> dict:
    return restart_course(db, _course_or_404(db, course_id), _student_or_404(db, body.student_id))


@router.get("/kc/tutor/courses/{course_id}/placement")
def get_course_placement(
    course_id: uuid.UUID,
    student_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    return placement_summary(db, _course_or_404(db, course_id), _student_or_404(db, student_id))


@router.post("/kc/tutor/courses/{course_id}/placement/start")
def post_course_placement_start(
    course_id: uuid.UUID,
    body: PlacementStudentIn,
    db: Session = Depends(get_db),
) -> dict:
    return start_placement(db, _course_or_404(db, course_id), _student_or_404(db, body.student_id))


@router.post("/kc/tutor/courses/{course_id}/placement/answer")
def post_course_placement_answer(
    course_id: uuid.UUID,
    body: PlacementAnswerIn,
    db: Session = Depends(get_db),
) -> dict:
    return answer_placement_probe(
        db,
        goal=_course_or_404(db, course_id),
        student=_student_or_404(db, body.student_id),
        kc_id=body.kc_id,
        choice_id=body.choice_id,
        answer=body.answer,
        unsure=body.unsure,
    )


@router.post("/kc/tutor/courses/{course_id}/placement/skip")
def post_course_placement_skip(
    course_id: uuid.UUID,
    body: PlacementStudentIn,
    db: Session = Depends(get_db),
) -> dict:
    return skip_placement(
        db,
        goal=_course_or_404(db, course_id),
        student=_student_or_404(db, body.student_id),
    )


@router.post("/kc/tutor/courses/{course_id}/placement/unit/{unit_index}/start")
def post_unit_jump_placement_start(
    course_id: uuid.UUID,
    unit_index: int,
    body: PlacementStudentIn,
    db: Session = Depends(get_db),
) -> dict:
    res = start_unit_jump_placement(
        db,
        _course_or_404(db, course_id),
        _student_or_404(db, body.student_id),
        unit_index,
    )
    db.commit()
    return res


@router.post("/kc/tutor/courses/{course_id}/placement/unit/{unit_index}/answer")
def post_unit_jump_placement_answer(
    course_id: uuid.UUID,
    unit_index: int,
    body: PlacementAnswerIn,
    db: Session = Depends(get_db),
) -> dict:
    res = answer_unit_jump_probe(
        db,
        goal=_course_or_404(db, course_id),
        student=_student_or_404(db, body.student_id),
        unit_index=unit_index,
        kc_id=body.kc_id,
        choice_id=body.choice_id,
        answer=body.answer,
        unsure=body.unsure,
    )
    db.commit()
    return res


@router.post("/kc/tutor/courses/{course_id}/warmups/{kc_id}/submit")
def post_course_warmup_submit(
    course_id: uuid.UUID,
    kc_id: uuid.UUID,
    body: WarmupSubmitIn,
    db: Session = Depends(get_db),
) -> dict:
    return submit_warmup_check(
        db,
        goal=_course_or_404(db, course_id),
        student=_student_or_404(db, body.student_id),
        node=_node_or_404(db, kc_id),
        answer=body.answer,
        choice_id=body.choice_id,
    )


@router.post("/kc/tutor/sessions")
def post_tutor_session(body: OpenSessionIn, db: Session = Depends(get_db)) -> dict:
    student = _student_or_404(db, body.student_id)
    goal = _course_or_404(db, body.course_id)
    node = _node_or_404(db, body.kc_id)
    return session_out(
        db,
        open_session(
            db,
            student,
            goal,
            node,
            tutor_profile_id=body.tutor_profile_id,
            fast_open=body.fast_open,
        ),
    )


def _session_or_404(db: Session, session_id: uuid.UUID):
    from app.models import KcSession

    row = db.get(KcSession, session_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That session is not open.")
    return row


@router.get("/kc/tutor/sessions/{session_id}")
def get_tutor_session(session_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return session_out(db, _session_or_404(db, session_id))


@router.put("/kc/tutor/sessions/{session_id}/overlay")
def put_session_overlay(
    session_id: uuid.UUID,
    body: dict = Body(...),
    db: Session = Depends(get_db),
) -> dict:
    """Store this chat's levers. The shared tutor profile is not written."""
    from app.session_overlay import save_session_overlay

    session = _session_or_404(db, session_id)
    if session.status != "in_progress":
        raise HTTPException(status_code=422, detail="This session is already finished.")
    try:
        save_session_overlay(session, body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return session_out(db, session)


@router.get("/kc/tutor/variables")
def get_tutor_variables(
    student_id: uuid.UUID | None = None,
    course_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    tutor_profile_id: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    from app.kc import _tutor_meta_dict
    from app.models import KcSession
    from app.tutor_profile import resolve_active_profile

    variables = tutor_variables(
        db,
        student_id=student_id,
        course_id=course_id,
        session_id=session_id,
        tutor_profile_id=tutor_profile_id,
    )
    sess = db.get(KcSession, session_id) if session_id is not None else None
    stud = (
        _student_or_404(db, sess.student_id)
        if sess is not None
        else (_student_or_404(db, student_id) if student_id is not None else None)
    )
    profile = resolve_active_profile(db, session=sess, student=stud, profile_id=tutor_profile_id)
    from app.models import effective_child_profile

    child = effective_child_profile(stud) if stud is not None else None
    return {
        "variables": variables,
        "tutor_model": "" if child is None else child["tutor_model"],
        **_tutor_meta_dict(profile),
    }


@router.get("/kc/tutor/sessions/{session_id}/prompt")
def get_tutor_prompt(session_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return prompt_for(db, _session_or_404(db, session_id))


@router.post("/kc/tutor/sessions/{session_id}/speech")
def post_tutor_speech(session_id: uuid.UUID, body: SpeechIn, db: Session = Depends(get_db)) -> dict:
    session = _session_or_404(db, session_id)
    if body.phase == "claim":
        return claim_speech_opening(db, session, body.turn_id or "", body.revision)
    if body.turn_id:
        return commit_speech_opening(
            db,
            session,
            turn_id=body.turn_id,
            content=body.content,
            generated_mcq=body.generated_mcq,
            safety_flag=body.safety_flag,
            item_decision=body.item_decision,
        )
    return record_speech(
        db,
        session,
        body.content,
        body.generated_mcq,
        body.safety_flag,
        body.item_decision,
    )


@router.post("/kc/tutor/sessions/{session_id}/turn")
def post_tutor_turn(session_id: uuid.UUID, body: TurnIn, db: Session = Depends(get_db)) -> dict:
    return turn(
        db,
        _session_or_404(db, session_id),
        body.answer,
        body.turn_id,
        body.revision,
        body.intent,
        body.item_id,
        body.check_id,
        body.choice_index,
        body.sureness,
        body.depth,
    )


class TurnReleaseIn(BaseModel):
    turn_id: str


@router.post("/kc/tutor/sessions/{session_id}/turn/release")
def post_tutor_turn_release(session_id: uuid.UUID, body: TurnReleaseIn, db: Session = Depends(get_db)) -> dict:
    from app.turn_receipt import release_answer_claim

    return release_answer_claim(db, _session_or_404(db, session_id), body.turn_id)


class QuickCheckPreviewIn(BaseModel):
    reply: str = ""
    quick_check: dict | None = None


@router.post("/kc/tutor/sessions/{session_id}/quick-check/preview")
def post_quick_check_preview(session_id: uuid.UUID, body: QuickCheckPreviewIn, db: Session = Depends(get_db)) -> dict:
    from app.item_loop import preview_quick_check

    return preview_quick_check(db, _session_or_404(db, session_id), body.reply, body.quick_check)


@router.post("/kc/tutor/sessions/{session_id}/decision")
def post_tutor_decision(session_id: uuid.UUID, body: DecisionIn, db: Session = Depends(get_db)) -> dict:
    return apply_decision(db, _session_or_404(db, session_id), body.model_dump())


@router.post("/kc/tutor/sessions/{session_id}/turn/complete")
def post_tutor_turn_complete(session_id: uuid.UUID, body: DecisionIn, db: Session = Depends(get_db)) -> dict:
    from app.tutor_turn import complete_answer_turn

    return complete_answer_turn(db, _session_or_404(db, session_id), body.model_dump())


@router.post("/kc/tutor/sessions/{session_id}/speech/complete")
def post_tutor_speech_complete(session_id: uuid.UUID, body: SpeechIn, db: Session = Depends(get_db)) -> dict:
    from app.tutor_turn import complete_opening_turn

    return complete_opening_turn(db, _session_or_404(db, session_id), body.model_dump())


class FinishIn(BaseModel):
    revision: int


@router.post("/kc/tutor/sessions/{session_id}/items/finish")
def post_items_finish(session_id: uuid.UUID, body: FinishIn, db: Session = Depends(get_db)) -> dict:
    from app.item_loop import finish_item_session

    session = _session_or_404(db, session_id)
    if session.recipe != "item_walk":
        raise HTTPException(status_code=422, detail="This session is not a goals lesson.")
    return finish_item_session(db, session, body.revision)


@router.get("/kc/students/{student_id}/learner-notes")
def get_learner_notes(student_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    from app.item_memory import list_notes

    return list_notes(db, _student_or_404(db, student_id))


@router.delete("/kc/students/{student_id}/learner-notes/{note_id}")
def delete_learner_note(student_id: uuid.UUID, note_id: str, db: Session = Depends(get_db)) -> dict:
    from app.item_memory import delete_note

    return delete_note(db, _student_or_404(db, student_id), note_id)


class SuggestionIn(BaseModel):
    action: str


@router.post("/kc/students/{student_id}/learner-notes/suggestions/{suggestion_id}")
def post_learner_suggestion(
    student_id: uuid.UUID, suggestion_id: str, body: SuggestionIn, db: Session = Depends(get_db)
) -> dict:
    from app.item_memory import decide_suggestion

    return decide_suggestion(db, _student_or_404(db, student_id), suggestion_id, body.action)


@router.post("/kc/tutor/sessions/{session_id}/course-summary-prompt")
def post_course_summary_prompt(session_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    from app.item_memory import course_summary_prompt

    session = _session_or_404(db, session_id)
    student = _student_or_404(db, session.student_id)
    goal = _course_or_404(db, session.goal_id)
    return course_summary_prompt(db, student, goal)


class CourseSummaryIn(BaseModel):
    child: str = ""
    parent: str = ""


@router.post("/kc/tutor/sessions/{session_id}/course-summary")
def post_course_summary(session_id: uuid.UUID, body: CourseSummaryIn, db: Session = Depends(get_db)) -> dict:
    from app.item_memory import store_course_summary

    session = _session_or_404(db, session_id)
    student = _student_or_404(db, session.student_id)
    goal = _course_or_404(db, session.goal_id)
    return store_course_summary(db, student, goal, body.child, body.parent)


class WonderIn(BaseModel):
    text: str
    source: str = "child"


@router.post("/kc/tutor/sessions/{session_id}/wonders")
def post_wonder(session_id: uuid.UUID, body: WonderIn, db: Session = Depends(get_db)) -> dict:
    from app.item_wonder import save_wonder

    session = _session_or_404(db, session_id)
    student = _student_or_404(db, session.student_id)
    goal = _course_or_404(db, session.goal_id)
    node = _node_or_404(db, session.kc_id)
    saved = save_wonder(db, student, goal, text=body.text, source=body.source, node=node, session=session)
    return saved or {"saved": False}


class WonderStatusIn(BaseModel):
    status: str


@router.put("/kc/wonders/{wonder_id}")
def put_wonder(wonder_id: uuid.UUID, body: WonderStatusIn, db: Session = Depends(get_db)) -> dict:
    from app.item_wonder import set_status

    return set_status(db, wonder_id, body.status)


@router.get("/kc/sessions", response_model=list[KcChatSummary])
def list_kc_chats(
    student_id: uuid.UUID | None = None,
    include_test: bool = False,
    db: Session = Depends(get_db),
) -> list[KcChatSummary]:
    return kc_chat_summaries(db, student_id, include_test=include_test)


@router.get("/kc/sessions/{session_id}", response_model=KcChatDetail)
def get_kc_chat(session_id: uuid.UUID, db: Session = Depends(get_db)) -> KcChatDetail:
    return kc_chat_detail(db, session_id)


@router.post("/kc/tutor/sessions/{session_id}/tester-notes", response_model=TesterNoteOut)
def post_tester_note(
    session_id: uuid.UUID, body: TesterNoteIn, db: Session = Depends(get_db)
) -> dict:
    return save_tester_note(
        db,
        _session_or_404(db, session_id),
        note=body.note,
        suggestion=body.suggestion,
        anchor_message_id=body.anchor_message_id,
        reply_in_flight=body.reply_in_flight,
    )


@router.get("/kc/tester-notes", response_model=list[TesterNoteOut])
def get_tester_notes(
    student_id: uuid.UUID | None = None,
    course_id: uuid.UUID | None = None,
    include_test: bool = True,
    db: Session = Depends(get_db),
) -> list[dict]:
    return list_tester_notes(
        db, student_id=student_id, course_id=course_id, include_test=include_test
    )


@router.post("/kc/sessions/{session_id}/model-prompts", response_model=ModelPromptOut)
def post_kc_model_prompt(
    session_id: uuid.UUID, body: ModelPromptIn, db: Session = Depends(get_db)
) -> ModelPromptOut:
    return kc_prompt_out(
        append_kc_model_prompt(
            db,
            _session_or_404(db, session_id),
            body.system_prompt,
            list(body.messages),
            body.model,
            body.message_id,
            list(body.rubric_met),
            body.misconception,
            body.decision,
        )
    )


@router.post("/kc/sessions/{session_id}/token-usage", response_model=TokenUsageTurn)
def post_token_usage(
    session_id: uuid.UUID, body: TokenUsageIn, db: Session = Depends(get_db)
) -> dict:
    row = record_token_usage(
        db, _session_or_404(db, session_id),
        kind=body.kind, model=body.model,
        input_tokens=body.input_tokens, output_tokens=body.output_tokens,
        cached_tokens=body.cached_tokens, message_id=body.message_id,
    )
    if body.kind == "answer":
        refresh_harness_session_cost(db, session_id)
    return usage_out(row)


@router.get("/kc/token-usage")
def get_token_usage(
    student_id: uuid.UUID | None = None,
    start: date | None = None,
    end: date | None = None,
    all_time: bool = False,
    model: str | None = None,
    audience: str = "both",
    db: Session = Depends(get_db),
) -> dict:
    return usage_report(
        db,
        student_id=student_id,
        start=start,
        end=end,
        all_time=all_time,
        model=model,
        audience=audience,
    )
