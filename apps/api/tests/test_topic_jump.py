"""Learners can open a later topic without completing or wiping earlier ones."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.kc import _current_topic, _first_unfinished_unit
from app.main import app
from app.models import KcEdge, KcGoal, KcNode, KcSession, KcState, Student
from tests.goals_helpers import goals_spec

client = TestClient(app)


def _block(title: str) -> list[dict]:
    return [
        {
            "id": "blk-1",
            "type": "topic_goal",
            "data": {"topic": title, "goal": f"Explain {title}."},
        }
    ]


def _seed_chain() -> tuple[Student, KcGoal, list[KcNode]]:
    suffix = uuid.uuid4().hex[:6]
    db = SessionLocal()
    try:
        student = Student(slug=f"jump-{suffix}", display_name=f"Jump {suffix}", age=12)
        db.add(student)
        db.flush()
        nodes = []
        for index, title in enumerate(("First idea", "Second idea", "Third idea"), start=1):
            node = KcNode(
                code=f"jump-{suffix}-{index}",
                title=title,
                core_truth=f"{title} is true.",
                prerequisite_codes=[] if index == 1 else [f"jump-{suffix}-{index - 1}"],
                blocks=[],
                learning_spec=goals_spec(),
            )
            db.add(node)
            nodes.append(node)
        db.flush()
        for idx in range(1, len(nodes)):
            db.add(KcEdge(from_kc=nodes[idx - 1].id, to_kc=nodes[idx].id, kind="prerequisite_of", weight=1.0))
        goal = KcGoal(
            code=f"jump-course-{suffix}",
            title="Jump Course",
            description="Three ordered topics.",
            audience="12-14",
            kind="mastery",
            target_kc_ids=[str(node.id) for node in nodes],
            ready=True,
            lesson_format="items",
        )
        db.add(goal)
        db.commit()
        db.refresh(student)
        db.refresh(goal)
        for node in nodes:
            db.refresh(node)
        return student, goal, nodes
    finally:
        db.close()


def test_first_unfinished_topic_stays_in_course_order() -> None:
    units = [
        {"id": "a", "code": "a", "title": "A", "status": "not_started"},
        {"id": "b", "code": "b", "title": "B", "status": "not_started"},
        {"id": "c", "code": "c", "title": "C", "status": "in_progress"},
    ]
    assert _first_unfinished_unit(units)["id"] == "a"
    assert _current_topic({"units": units})["id"] == "a"


def test_opening_a_later_topic_does_not_complete_or_erase_earlier_ones() -> None:
    student, goal, nodes = _seed_chain()
    student_id = str(student.id)
    course_id = str(goal.id)
    later_id = str(nodes[2].id)

    opened = client.post(
        "/kc/tutor/sessions",
        json={
            "student_id": student_id,
            "course_id": course_id,
            "kc_id": later_id,
            "fast_open": True,
        },
    )
    assert opened.status_code == 200, opened.text
    assert opened.json()["kc_id"] == later_id

    progress = client.get(f"/kc/tutor/courses/{course_id}?student_id={student_id}")
    assert progress.status_code == 200, progress.text
    units = [unit for unit in progress.json()["units"] if not unit.get("patch")]
    by_id = {unit["id"]: unit for unit in units}
    assert [unit["id"] for unit in units] == [str(node.id) for node in nodes]
    assert by_id[str(nodes[0].id)]["status"] == "not_started"
    assert by_id[str(nodes[1].id)]["status"] == "not_started"
    assert by_id[later_id]["status"] == "in_progress"
    assert by_id[str(nodes[0].id)]["child_status"] == "Up Next"
    assert by_id[str(nodes[1].id)]["child_status"] == "Locked"
    assert progress.json()["completed_count"] == 0

    started = client.post(
        "/kc/tutor/start",
        json={"student_id": student_id, "course_id": course_id},
    )
    assert started.status_code == 200, started.text
    assert started.json()["kc_id"] == str(nodes[0].id)

    cards = client.get(f"/kc/tutor/courses?student_id={student_id}").json()
    card = next(item for item in cards if item["id"] == course_id)
    assert card["current_topic"]["id"] == str(nodes[0].id)

    db = SessionLocal()
    try:
        earlier_state = db.scalar(
            select(KcState).where(KcState.student_id == student.id, KcState.kc_id == nodes[0].id)
        )
        assert earlier_state is None or earlier_state.status not in {"known", "fragile"}
        later_session = db.scalar(
            select(KcSession).where(
                KcSession.student_id == student.id,
                KcSession.kc_id == nodes[2].id,
                KcSession.status == "in_progress",
            )
        )
        assert later_session is not None
    finally:
        db.close()
