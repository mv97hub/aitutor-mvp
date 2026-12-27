"""Parent portal: parents, the children they follow, and parent-safe chats and progress."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.blind_evaluator import course_exam_summary
from app.database import get_db
from app.graph2 import build_radar_payload
from app.kc import _course_or_404, network, progress, tutor_courses
from app.parent_copilot import (
    DEFAULT_SHARE_TTL_DAYS,
    apply_parent_intervention,
    create_teacher_share_token,
    get_parent_copilot_summary,
    list_teacher_share_tokens,
    revoke_teacher_share_token,
)
from app.parent_library import (
    LibraryDetail,
    LibraryPage,
    LibraryRatingIn,
    library_course,
    list_library,
    save_library_rating,
)
from app.parent_courses import (
    DescribeFailureIn,
    DescribePromptIn,
    DescribePromptOut,
    DescribeResultIn,
    ParentBuilderIn,
    ParentBuilderOut,
    ParentCourseCreate,
    ParentCourseOut,
    ParentGoalsIn,
    ParentMapsIn,
    PublishIn,
    create_parent_course,
    delete_parent_draft,
    list_parent_courses,
    mark_describe_failure,
    parent_builder,
    publish_parent_course,
    read_request_prompt,
    save_parent_builder,
    save_parent_course_maps,
    preview_parent_course_outline,
    accept_parent_course_outline,
    discard_parent_course_outline,
    save_parent_lesson_goals,
    similar_published_courses,
    store_read_request,
    _owned_course,
)
from app.parents import (
    ParentChatDetail,
    ParentChatSummary,
    ParentCreate,
    ParentDashboardOut,
    ParentOut,
    ParentStudentsIn,
    create_parent,
    linked_student_outs,
    list_parents,
    parent_chat_detail,
    parent_chat_summaries,
    parent_dashboard,
    parent_or_404,
    parent_out,
    require_linked_child,
    set_linked_students,
)
from app.schemas import StudentOut

router = APIRouter()


@router.get("/parents", response_model=list[ParentOut])
def get_parents(db: Session = Depends(get_db)) -> list[ParentOut]:
    return list_parents(db)


@router.post("/parents", response_model=ParentOut)
def post_parent(body: ParentCreate, db: Session = Depends(get_db)) -> ParentOut:
    return create_parent(db, body.name)


@router.get("/parents/{parent_id}", response_model=ParentOut)
def get_parent(parent_id: uuid.UUID, db: Session = Depends(get_db)) -> ParentOut:
    return parent_out(db, parent_or_404(db, parent_id))


@router.get("/parents/{parent_id}/dashboard", response_model=ParentDashboardOut)
def get_parent_dashboard(parent_id: uuid.UUID, db: Session = Depends(get_db)) -> ParentDashboardOut:
    return parent_dashboard(db, parent_id)


@router.get("/parents/{parent_id}/students", response_model=list[StudentOut])
def get_parent_students(parent_id: uuid.UUID, db: Session = Depends(get_db)) -> list[StudentOut]:
    return linked_student_outs(db, parent_id)


@router.put("/parents/{parent_id}/students", response_model=list[StudentOut])
def put_parent_students(
    parent_id: uuid.UUID, body: ParentStudentsIn, db: Session = Depends(get_db)
) -> list[StudentOut]:
    return set_linked_students(db, parent_id, body.student_ids)


@router.get("/parents/{parent_id}/library", response_model=LibraryPage)
def get_parent_library(
    parent_id: uuid.UUID,
    q: str = "",
    audience: list[str] = Query(default_factory=list),
    maker: str = "",
    sort: str = "title",
    page: int = 1,
    min_rating: int = 0,
    db: Session = Depends(get_db),
) -> LibraryPage:
    return list_library(
        db, parent_id, q=q, audiences=audience, maker=maker, sort=sort, page=page, min_rating=min_rating
    )


@router.get("/parents/{parent_id}/library/{course_id}", response_model=LibraryDetail)
def get_parent_library_course(
    parent_id: uuid.UUID, course_id: uuid.UUID, db: Session = Depends(get_db)
) -> LibraryDetail:
    return library_course(db, parent_id, course_id)


@router.put("/parents/{parent_id}/library/{course_id}/rating", response_model=LibraryDetail)
def put_parent_library_rating(
    parent_id: uuid.UUID,
    course_id: uuid.UUID,
    body: LibraryRatingIn,
    db: Session = Depends(get_db),
) -> LibraryDetail:
    return save_library_rating(db, parent_id, course_id, body.stars, body.comment)


@router.get("/parents/{parent_id}/courses", response_model=list[ParentCourseOut])
def get_parent_courses(parent_id: uuid.UUID, db: Session = Depends(get_db)) -> list[ParentCourseOut]:
    return list_parent_courses(db, parent_id)


@router.post("/parents/{parent_id}/courses", response_model=ParentCourseOut)
def post_parent_course(
    parent_id: uuid.UUID, body: ParentCourseCreate, db: Session = Depends(get_db)
) -> ParentCourseOut:
    return create_parent_course(db, parent_id, body)


@router.delete("/parents/{parent_id}/courses/{course_id}")
def delete_parent_course(parent_id: uuid.UUID, course_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    delete_parent_draft(db, parent_id, course_id)
    return {"deleted": True}


@router.get("/parents/{parent_id}/courses/{course_id}", response_model=ParentBuilderOut)
def get_parent_builder(parent_id: uuid.UUID, course_id: uuid.UUID, db: Session = Depends(get_db)) -> ParentBuilderOut:
    return parent_builder(db, parent_id, course_id)


@router.patch("/parents/{parent_id}/courses/{course_id}", response_model=ParentBuilderOut)
def patch_parent_builder(
    parent_id: uuid.UUID, course_id: uuid.UUID, body: ParentBuilderIn, db: Session = Depends(get_db)
) -> ParentBuilderOut:
    return save_parent_builder(db, parent_id, course_id, body)


@router.get("/parents/{parent_id}/courses/{course_id}/title-check")
def get_parent_title_check(
    parent_id: uuid.UUID, course_id: uuid.UUID, title: str = "", db: Session = Depends(get_db)
) -> dict:
    goal = _owned_course(db, parent_id, course_id)
    found = similar_published_courses(db, title or goal.title, goal.id)
    return {"similar": [item.model_dump(mode="json") for item in found]}


@router.put("/parents/{parent_id}/courses/{course_id}/maps")
def put_parent_course_maps(
    parent_id: uuid.UUID,
    course_id: uuid.UUID,
    body: ParentMapsIn,
    db: Session = Depends(get_db),
) -> dict:
    return save_parent_course_maps(db, parent_id, course_id, body)


class ParentRegionIn(BaseModel):
    region: str = ""


@router.post("/parents/{parent_id}/courses/{course_id}/map-outlines/preview")
def post_parent_outline_preview(
    parent_id: uuid.UUID,
    course_id: uuid.UUID,
    body: ParentRegionIn,
    db: Session = Depends(get_db),
) -> dict:
    return preview_parent_course_outline(db, parent_id, course_id, body.region)


@router.post("/parents/{parent_id}/courses/{course_id}/map-outlines/accept")
def post_parent_outline_accept(
    parent_id: uuid.UUID,
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    return accept_parent_course_outline(db, parent_id, course_id)


@router.post("/parents/{parent_id}/courses/{course_id}/map-outlines/discard")
def post_parent_outline_discard(
    parent_id: uuid.UUID,
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    return discard_parent_course_outline(db, parent_id, course_id)


@router.put("/parents/{parent_id}/courses/{course_id}/lessons/{node_id}/goals")
def put_parent_lesson_goals(
    parent_id: uuid.UUID,
    course_id: uuid.UUID,
    node_id: uuid.UUID,
    body: ParentGoalsIn,
    db: Session = Depends(get_db),
) -> dict:
    return save_parent_lesson_goals(db, parent_id, course_id, node_id, body)


@router.post("/parents/{parent_id}/courses/{course_id}/publish", response_model=ParentBuilderOut)
def post_parent_publish(
    parent_id: uuid.UUID, course_id: uuid.UUID, body: PublishIn, db: Session = Depends(get_db)
) -> ParentBuilderOut:
    return publish_parent_course(db, parent_id, course_id, body)


@router.post("/parents/{parent_id}/courses/{course_id}/describe/prompt", response_model=DescribePromptOut)
def post_describe_prompt(
    parent_id: uuid.UUID, course_id: uuid.UUID, body: DescribePromptIn, db: Session = Depends(get_db)
) -> DescribePromptOut:
    return read_request_prompt(db, parent_id, course_id, body)


@router.post("/parents/{parent_id}/courses/{course_id}/describe", response_model=ParentBuilderOut)
def post_describe_result(
    parent_id: uuid.UUID, course_id: uuid.UUID, body: DescribeResultIn, db: Session = Depends(get_db)
) -> ParentBuilderOut:
    return store_read_request(db, parent_id, course_id, body)


@router.post("/parents/{parent_id}/courses/{course_id}/describe/failure", response_model=ParentBuilderOut)
def post_describe_failure(
    parent_id: uuid.UUID, course_id: uuid.UUID, body: DescribeFailureIn, db: Session = Depends(get_db)
) -> ParentBuilderOut:
    return mark_describe_failure(db, parent_id, course_id, body)


@router.get(
    "/parents/{parent_id}/children/{student_id}/sessions",
    response_model=list[ParentChatSummary],
)
def get_parent_chats(
    parent_id: uuid.UUID, student_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[ParentChatSummary]:
    return parent_chat_summaries(db, parent_id, student_id)


@router.get(
    "/parents/{parent_id}/children/{student_id}/sessions/{session_id}",
    response_model=ParentChatDetail,
)
def get_parent_chat(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ParentChatDetail:
    return parent_chat_detail(db, parent_id, student_id, session_id)


@router.get("/parents/{parent_id}/children/{student_id}/courses")
def get_parent_child_courses(
    parent_id: uuid.UUID, student_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[dict]:
    require_linked_child(db, parent_id, student_id)
    return tutor_courses(db, student_id=student_id)


@router.get("/parents/{parent_id}/children/{student_id}/courses/{course_id}/progress")
def get_parent_child_progress(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    student = require_linked_child(db, parent_id, student_id)
    return progress(db, _course_or_404(db, course_id), student)


@router.get("/parents/{parent_id}/children/{student_id}/courses/{course_id}/network")
def get_parent_child_network(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    require_linked_child(db, parent_id, student_id)
    return network(db, _course_or_404(db, course_id))


class GoalPriorityIn(BaseModel):
    kc_id: str
    item_id: str
    priority: str


@router.put("/parents/{parent_id}/children/{student_id}/courses/{course_id}/goal-priority")
def put_goal_priority(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    course_id: uuid.UUID,
    body: GoalPriorityIn,
    db: Session = Depends(get_db),
) -> dict:
    from app.item_memory import set_goal_priority
    from app.models import KcNode

    student = require_linked_child(db, parent_id, student_id)
    goal = _course_or_404(db, course_id)
    try:
        node_id = uuid.UUID(body.kc_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="That lesson was not found.") from exc
    node = db.get(KcNode, node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="That lesson was not found.")
    return {"goals": set_goal_priority(db, student, goal, node, body.item_id, body.priority)}


@router.get("/parents/{parent_id}/children/{student_id}/radar")
def get_parent_child_radar(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    student = require_linked_child(db, parent_id, student_id)
    return build_radar_payload(db, student.id)


@router.get("/parents/{parent_id}/children/{student_id}/courses/{course_id}/exam")
def get_parent_child_course_exam(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    course_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    student = require_linked_child(db, parent_id, student_id)
    course = _course_or_404(db, course_id)
    return course_exam_summary(db, goal_id=course.id, student_id=student.id)


class ParentInterventionIn(BaseModel):
    course_id: uuid.UUID
    course_mode: str | None = None
    locks: dict | None = None


class TeacherShareCreateIn(BaseModel):
    course_id: uuid.UUID | None = None
    label: str = Field(default="", max_length=120)
    expires_in_days: int = Field(default=DEFAULT_SHARE_TTL_DAYS, ge=1, le=180)


class HouseholdCoopQuestIn(BaseModel):
    enabled: bool = True
    weekly_target: int = Field(default=6, ge=2, le=30)
    reward_note: str = Field(default="", max_length=160)


@router.post("/parents/{parent_id}/coop-quest")
def post_parent_coop_quest(
    parent_id: uuid.UUID,
    body: HouseholdCoopQuestIn,
    db: Session = Depends(get_db),
) -> dict:
    from app.habit_engine import configure_household_coop_quest

    parent = parent_or_404(db, parent_id)
    out = configure_household_coop_quest(
        db,
        parent,
        enabled=body.enabled,
        weekly_target=body.weekly_target,
        reward_note=body.reward_note,
    )
    db.commit()
    return out


@router.get("/parents/{parent_id}/children/{student_id}/copilot")
def get_parent_child_copilot(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    return get_parent_copilot_summary(db, parent_id=parent_id, student_id=student_id)


@router.post("/parents/{parent_id}/children/{student_id}/interventions/apply")
def post_parent_child_intervention(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    body: ParentInterventionIn,
    db: Session = Depends(get_db),
) -> dict:
    out = apply_parent_intervention(
        db,
        parent_id=parent_id,
        student_id=student_id,
        goal_id=body.course_id,
        locks=body.locks,
        course_mode=body.course_mode,
    )
    db.commit()
    return out


@router.get("/parents/{parent_id}/children/{student_id}/teacher-shares")
def get_parent_child_teacher_shares(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[dict]:
    return list_teacher_share_tokens(db, parent_id=parent_id, student_id=student_id)


@router.post("/parents/{parent_id}/children/{student_id}/teacher-shares")
def post_parent_child_teacher_share(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    body: TeacherShareCreateIn,
    db: Session = Depends(get_db),
) -> dict:
    out = create_teacher_share_token(
        db,
        parent_id=parent_id,
        student_id=student_id,
        goal_id=body.course_id,
        label=body.label,
        expires_in_days=body.expires_in_days,
    )
    db.commit()
    return out


@router.delete("/parents/{parent_id}/children/{student_id}/teacher-shares/{share_id}")
def delete_parent_child_teacher_share(
    parent_id: uuid.UUID,
    student_id: uuid.UUID,
    share_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict:
    out = revoke_teacher_share_token(
        db,
        parent_id=parent_id,
        student_id=student_id,
        share_id=share_id,
    )
    db.commit()
    return out
