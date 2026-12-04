"""Completion percent for the Course Library. No model is called.

Finishing the last lesson stamps that run once. A restart keeps the old stamp
and adds a run with none. A test child's runs are excluded. Zero runs says
that nobody has started.
"""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import delete, or_, select

from app.database import SessionLocal
from app.kc import _stamp_run_finished
from app.main import app
from app.models import (
    KcCourseRun,
    KcCreatorMessage,
    KcEdge,
    KcGoal,
    KcMessage,
    KcModelPrompt,
    KcNode,
    KcSession,
    KcState,
    Parent,
    Student,
)
from app.run_completion import backfill_completed_runs
from app.seed import seed

client = TestClient(app)


def _parent() -> str:
    created = client.post("/parents", json={"name": f"ZZ Finish Parent {uuid.uuid4().hex[:6]}"})
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _post_answer(session_id: str, answer: str) -> None:
    posted = client.post(f"/kc/tutor/sessions/{session_id}/turn", json={"answer": answer})
    assert posted.status_code == 200, posted.text


def _decide(session_id: str, answer: str, decision: str = "stay", reply: str = "Noted.", **extra: object) -> dict:
    if extra.get("substep_passed"):
        current = client.get(f"/kc/tutor/sessions/{session_id}")
        if current.status_code == 200 and current.json().get("active_substep") == "explain":
            _decide(session_id, "Got it - move on", reply="What is the idea?")
    _post_answer(session_id, answer)
    body = {"reply": reply, "decision": decision, "rubric_met": [], **extra}
    decided = client.post(f"/kc/tutor/sessions/{session_id}/decision", json=body)
    assert decided.status_code == 200, decided.text
    return decided.json()


def _finish(session_id: str) -> dict:
    current = client.get(f"/kc/tutor/sessions/{session_id}")
    assert current.status_code == 200, current.text
    before = current.json()["step"]
    landed = _decide(session_id, "The idea is clear.", reply="Summary check.", substep_passed=True)
    if landed.get("unit_complete") or landed["step"] == before + 1:
        return landed
    return _decide(
        session_id,
        "move on",
        decision="complete",
        reply="This unit is complete.",
        block_complete=True,
    )


def _ready_course(code: str, title: str) -> tuple[str, str]:
    created = client.post(
        "/kc/courses",
        json={
            "code": code,
            "title": title,
            "description": "One lesson.",
            "audience": "9-11",
            "kind": "mastery",
        },
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    pushed = client.post(
        f"/kc/courses/{course_id}/push",
        json={"components": [{"code": f"{code}-lesson", "title": "The lesson"}]},
    )
    assert pushed.status_code == 200, pushed.text
    node_id = pushed.json()["components"][0]["id"]
    saved = client.put(
        f"/kc/nodes/{node_id}",
        json={
            "title": "The lesson",
            "outline": "How the lesson works.",
            "core_truth": "Truth for the lesson.",
            "rubric": ["Check for the lesson."],
            "misconceptions": [],
            "prerequisite_codes": [],
            "encompasses_codes": [],
            "blocks": [
                {
                    "id": "blk-1",
                    "type": "topic_goal",
                    "data": {"topic": "The lesson", "goal": "Explain the lesson."},
                }
            ],
        },
    )
    assert saved.status_code == 200, saved.text
    ready = client.post(f"/kc/courses/{course_id}/ready")
    assert ready.status_code == 200, ready.text
    return course_id, node_id


def _drop(goal_ids: list[str], node_ids: list[str], parent_ids: list[str], student_ids: list[str]) -> None:
    db = SessionLocal()
    try:
        goal_uuids = [uuid.UUID(item) for item in goal_ids]
        node_uuids = [uuid.UUID(item) for item in node_ids]
        session_ids: list[uuid.UUID] = []
        if goal_uuids:
            session_ids.extend(db.scalars(select(KcSession.id).where(KcSession.goal_id.in_(goal_uuids))))
        if node_uuids:
            session_ids.extend(db.scalars(select(KcSession.id).where(KcSession.kc_id.in_(node_uuids))))
        session_ids = list(set(session_ids))
        if session_ids:
            db.execute(delete(KcModelPrompt).where(KcModelPrompt.session_id.in_(session_ids)))
            db.execute(delete(KcMessage).where(KcMessage.session_id.in_(session_ids)))
            db.execute(delete(KcSession).where(KcSession.id.in_(session_ids)))
        if node_uuids:
            db.execute(delete(KcCreatorMessage).where(KcCreatorMessage.node_id.in_(node_uuids)))
            db.execute(delete(KcEdge).where(or_(KcEdge.from_kc.in_(node_uuids), KcEdge.to_kc.in_(node_uuids))))
            db.execute(delete(KcState).where(KcState.kc_id.in_(node_uuids)))
            db.execute(delete(KcNode).where(KcNode.id.in_(node_uuids)))
        if goal_uuids:
            db.execute(delete(KcGoal).where(KcGoal.id.in_(goal_uuids)))
        if student_ids:
            db.execute(delete(Student).where(Student.id.in_([uuid.UUID(item) for item in student_ids])))
        if parent_ids:
            db.execute(delete(Parent).where(Parent.id.in_([uuid.UUID(item) for item in parent_ids])))
        db.commit()
    finally:
        db.close()


def test_finishing_the_last_lesson_stamps_once_and_a_restart_keeps_it() -> None:
    token = uuid.uuid4().hex[:8]
    parent_id = _parent()
    db = SessionLocal()
    seed(db)
    child = Student(slug=f"zz-finish-child-{token}", display_name=f"ZZ Finish Child {token}", age=10, is_test=False)
    tester = Student(slug=f"zz-finish-test-{token}", display_name=f"ZZ Finish Test {token}", age=10, is_test=True)
    db.add_all([child, tester])
    db.commit()
    child_id = str(child.id)
    tester_id = str(tester.id)
    db.close()
    course_id, node_id = _ready_course(f"zz-finish-{token}", f"ZZ Finish {token}")
    try:
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": child_id, "course_id": course_id, "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        finished = _finish(opened.json()["id"])
        assert finished["unit_complete"] is True
        assert finished["course_complete"] is True

        db = SessionLocal()
        try:
            runs = list(
                db.scalars(
                    select(KcCourseRun)
                    .where(KcCourseRun.student_id == uuid.UUID(child_id), KcCourseRun.goal_id == uuid.UUID(course_id))
                    .order_by(KcCourseRun.created_at)
                )
            )
            assert len(runs) == 1
            assert runs[0].completed_at is not None
            stamped = runs[0].completed_at
            session = db.get(KcSession, uuid.UUID(opened.json()["id"]))
            assert session is not None
            _stamp_run_finished(db, session)
            db.commit()
            db.refresh(runs[0])
            assert runs[0].completed_at == stamped
        finally:
            db.close()

        restarted = client.post(f"/kc/tutor/courses/{course_id}/restart", json={"student_id": child_id})
        assert restarted.status_code == 200, restarted.text
        db = SessionLocal()
        try:
            runs = list(
                db.scalars(
                    select(KcCourseRun)
                    .where(KcCourseRun.student_id == uuid.UUID(child_id), KcCourseRun.goal_id == uuid.UUID(course_id))
                    .order_by(KcCourseRun.created_at)
                )
            )
            assert len(runs) == 2
            assert runs[0].completed_at == stamped
            assert runs[1].completed_at is None
            db.add(KcCourseRun(student_id=uuid.UUID(tester_id), goal_id=uuid.UUID(course_id), completed_at=stamped))
            db.commit()
        finally:
            db.close()

        detail = client.get(f"/parents/{parent_id}/library/{course_id}")
        assert detail.status_code == 200, detail.text
        body = detail.json()
        assert body["starts"] == 2
        assert body["finished"] == 1
        assert body["completion_sentence"] == "1 of 2 starts finished"
        assert f"ZZ Finish Child {token}" not in detail.text
        assert f"ZZ Finish Test {token}" not in detail.text
        assert "email" not in detail.text
    finally:
        _drop([course_id], [node_id], [parent_id], [child_id, tester_id])


def test_backfill_stamps_the_latest_run_of_a_finished_child() -> None:
    token = uuid.uuid4().hex[:8]
    when = datetime(2026, 11, 2, 15, 0, tzinfo=timezone.utc)
    db = SessionLocal()
    goal_id = other_id = node_id = None
    child_id = tester_id = open_id = None
    try:
        node = KcNode(code=f"zz-backfill-lesson-{token}", title="Backfill lesson")
        child = Student(slug=f"zz-backfill-child-{token}", display_name="ZZ Backfill", age=10, is_test=False)
        tester = Student(slug=f"zz-backfill-test-{token}", display_name="ZZ Backfill Test", age=10, is_test=True)
        open_child = Student(slug=f"zz-backfill-open-{token}", display_name="ZZ Backfill Open", age=10, is_test=False)
        db.add_all([node, child, tester, open_child])
        db.flush()
        goal = KcGoal(
            code=f"zz-backfill-{token}",
            title=f"ZZ Backfill {token}",
            audience="9-11",
            ready=True,
            target_kc_ids=[str(node.id)],
        )
        other = KcGoal(
            code=f"zz-backfill-open-{token}",
            title=f"ZZ Backfill open {token}",
            audience="9-11",
            ready=True,
            target_kc_ids=[str(node.id)],
        )
        db.add_all([goal, other])
        db.flush()
        db.add(KcState(student_id=child.id, kc_id=node.id, status="known"))
        db.add(KcState(student_id=tester.id, kc_id=node.id, status="known"))
        db.add(KcState(student_id=open_child.id, kc_id=node.id, status="unknown"))
        older = KcCourseRun(
            student_id=child.id,
            goal_id=goal.id,
            created_at=when - timedelta(days=2),
        )
        latest = KcCourseRun(student_id=child.id, goal_id=goal.id, created_at=when - timedelta(days=1))
        test_run = KcCourseRun(student_id=tester.id, goal_id=goal.id, created_at=when)
        open_run = KcCourseRun(student_id=open_child.id, goal_id=other.id, created_at=when)
        db.add_all([older, latest, test_run, open_run])
        db.flush()
        db.add(
            KcSession(
                student_id=child.id,
                goal_id=goal.id,
                kc_id=node.id,
                course_run_id=latest.id,
                status="completed",
                updated_at=when,
            )
        )
        db.commit()
        goal_id, node_id = str(goal.id), str(node.id)
        other_id = str(other.id)
        child_id, tester_id, open_id = str(child.id), str(tester.id), str(open_child.id)
        latest_id, older_id = latest.id, older.id
        backfill_completed_runs(db)
        db.commit()
        db.expire_all()
        assert db.get(KcCourseRun, latest_id).completed_at == when
        assert db.get(KcCourseRun, older_id).completed_at is None
        assert db.get(KcCourseRun, test_run.id).completed_at is None
        assert db.get(KcCourseRun, open_run.id).completed_at is None
        backfill_completed_runs(db)
        db.commit()
        db.expire_all()
        assert db.get(KcCourseRun, latest_id).completed_at == when
        assert db.get(KcCourseRun, older_id).completed_at is None
    finally:
        db.close()
        goal_ids = [item for item in (goal_id, other_id) if item]
        student_ids = [item for item in (child_id, tester_id, open_id) if item]
        if goal_ids or node_id or student_ids:
            _drop(goal_ids, [node_id] if node_id else [], [], student_ids)


def test_zero_runs_says_nobody_started_and_finished_sorts_empty_last() -> None:
    token = uuid.uuid4().hex[:8]
    parent_id = _parent()
    goal_ids: list[str] = []
    child_id = ""
    db = SessionLocal()
    try:
        child = Student(slug=f"zz-sort-child-{token}", display_name=f"ZZ Sort {token}", age=10, is_test=False)
        db.add(child)
        db.flush()
        often = KcGoal(code=f"zz-sort-often-{token}", title=f"ZZ Often {token}", audience="9-11", ready=True)
        rarely = KcGoal(code=f"zz-sort-rare-{token}", title=f"ZZ Rare {token}", audience="9-11", ready=True)
        none = KcGoal(code=f"zz-sort-none-{token}", title=f"ZZ None {token}", audience="9-11", ready=True)
        db.add_all([often, rarely, none])
        db.flush()
        for _ in range(2):
            db.add(KcCourseRun(student_id=child.id, goal_id=often.id, completed_at=datetime.now(timezone.utc)))
        db.add(KcCourseRun(student_id=child.id, goal_id=often.id))
        db.add(KcCourseRun(student_id=child.id, goal_id=rarely.id, completed_at=datetime.now(timezone.utc)))
        db.add(KcCourseRun(student_id=child.id, goal_id=rarely.id))
        db.add(KcCourseRun(student_id=child.id, goal_id=rarely.id))
        db.commit()
        goal_ids = [str(often.id), str(rarely.id), str(none.id)]
        child_id = str(child.id)

        empty = client.get(f"/parents/{parent_id}/library/{none.id}")
        assert empty.status_code == 200, empty.text
        assert empty.json()["starts"] == 0
        assert empty.json()["finished"] == 0
        assert empty.json()["completion_sentence"] == "No one has started this yet."
        assert f"ZZ Sort {token}" not in empty.text

        listed = client.get(f"/parents/{parent_id}/library", params={"q": token, "sort": "finished"})
        assert listed.status_code == 200, listed.text
        titles = [item["title"] for item in listed.json()["courses"]]
        assert titles == [f"ZZ Often {token}", f"ZZ Rare {token}", f"ZZ None {token}"]
        often_row = listed.json()["courses"][0]
        assert often_row["starts"] == 3
        assert often_row["finished"] == 2
        assert listed.json()["courses"][2]["starts"] == 0
    finally:
        db.close()
        _drop(goal_ids, [], [parent_id], [child_id] if goal_ids else [])
