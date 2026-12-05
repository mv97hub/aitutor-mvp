"""Ratings and comments on the Course Library. No model is called.

A second save replaces the row. A comment over 280 characters is rejected.
A parent whose children have not started the course is rejected. The
response has no student name and no email.
"""

import uuid
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.database import SessionLocal
from app.main import app
from app.models import KcCourseRating, KcCourseRun, KcGoal, KcNode, KcSession, Parent, ParentStudent, Student
from app.parent_library import RATE_AFTER_START

client = TestClient(app)


def _parent(name: str) -> str:
    created = client.post("/parents", json={"name": name})
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _keys(value: object) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            found.add(str(key))
            found |= _keys(item)
        return found
    if isinstance(value, list):
        for item in value:
            found |= _keys(item)
    return found


def _drop(goal_ids: list[str], node_ids: list[str], parent_ids: list[str], student_ids: list[str]) -> None:
    db = SessionLocal()
    try:
        goal_uuids = [uuid.UUID(item) for item in goal_ids]
        if goal_uuids:
            db.execute(delete(KcCourseRating).where(KcCourseRating.goal_id.in_(goal_uuids)))
            db.execute(delete(KcSession).where(KcSession.goal_id.in_(goal_uuids)))
            db.execute(delete(KcCourseRun).where(KcCourseRun.goal_id.in_(goal_uuids)))
            db.execute(delete(KcGoal).where(KcGoal.id.in_(goal_uuids)))
        if node_ids:
            db.execute(delete(KcNode).where(KcNode.id.in_([uuid.UUID(item) for item in node_ids])))
        if student_ids:
            student_uuids = [uuid.UUID(item) for item in student_ids]
            db.execute(delete(ParentStudent).where(ParentStudent.student_id.in_(student_uuids)))
            db.execute(delete(Student).where(Student.id.in_(student_uuids)))
        if parent_ids:
            parent_uuids = [uuid.UUID(item) for item in parent_ids]
            db.execute(delete(KcCourseRating).where(KcCourseRating.parent_id.in_(parent_uuids)))
            db.execute(delete(ParentStudent).where(ParentStudent.parent_id.in_(parent_uuids)))
            db.execute(delete(Parent).where(Parent.id.in_(parent_uuids)))
        db.commit()
    finally:
        db.close()


def _rating_count(parent_id: str, course_id: str) -> int:
    db = SessionLocal()
    try:
        return int(
            db.scalar(
                select(func.count())
                .select_from(KcCourseRating)
                .where(
                    KcCourseRating.parent_id == uuid.UUID(parent_id),
                    KcCourseRating.goal_id == uuid.UUID(course_id),
                )
            )
            or 0
        )
    finally:
        db.close()


def test_a_second_save_replaces_the_row_and_a_long_comment_is_rejected() -> None:
    token = uuid.uuid4().hex[:8]
    child_name = f"ZZ Hidden Child {token}"
    rater_id = _parent(f"ZZ Rater {token}")
    other_id = _parent(f"ZZ Other Rater {token}")
    maker_id = _parent(f"ZZ Rating Maker {token}")
    goal_ids: list[str] = []
    node_ids: list[str] = []
    student_ids: list[str] = []
    db = SessionLocal()
    try:
        child = Student(slug=f"zz-rate-child-{token}", display_name=child_name, is_test=False, age=10)
        other_child = Student(slug=f"zz-rate-other-{token}", display_name=f"ZZ Other Child {token}", is_test=False, age=11)
        node = KcNode(code=f"zz-rate-node-{token}", title="A lesson")
        db.add_all([child, other_child, node])
        db.flush()
        course = KcGoal(
            code=f"zz-rate-course-{token}",
            title=f"ZZ Rated course {token}",
            description="A published course.",
            audience="9-11",
            ready=True,
            published_at=datetime(2026, 11, 28, 15, 0, tzinfo=timezone.utc),
            created_by_parent_id=uuid.UUID(maker_id),
            target_kc_ids=[str(node.id)],
        )
        draft = KcGoal(
            code=f"zz-rate-draft-{token}",
            title=f"ZZ Rated draft {token}",
            ready=False,
            created_by_parent_id=uuid.UUID(maker_id),
        )
        other_course = KcGoal(
            code=f"zz-rate-other-course-{token}",
            title=f"ZZ Other course {token}",
            audience="9-11",
            ready=True,
        )
        db.add_all([course, draft, other_course])
        db.flush()
        db.add(ParentStudent(parent_id=uuid.UUID(rater_id), student_id=child.id))
        db.add(ParentStudent(parent_id=uuid.UUID(other_id), student_id=other_child.id))
        db.add(KcCourseRun(student_id=child.id, goal_id=other_course.id))
        db.add(KcCourseRun(student_id=other_child.id, goal_id=course.id))
        db.commit()
        course_id = str(course.id)
        draft_id = str(draft.id)
        goal_ids = [course_id, draft_id, str(other_course.id)]
        node_ids = [str(node.id)]
        student_ids = [str(child.id), str(other_child.id)]

        blocked = client.put(
            f"/parents/{rater_id}/library/{course_id}/rating",
            json={"stars": 5, "comment": "Too soon"},
        )
        assert blocked.status_code == 403, blocked.text
        assert blocked.json()["detail"] == RATE_AFTER_START
        assert child_name not in blocked.text

        maker = client.put(
            f"/parents/{maker_id}/library/{course_id}/rating",
            json={"stars": 5, "comment": "I made it"},
        )
        assert maker.status_code == 403, maker.text
        assert maker.json()["detail"] == RATE_AFTER_START

        db.add(KcCourseRun(student_id=child.id, goal_id=course.id))
        db.commit()

        first = client.put(
            f"/parents/{rater_id}/library/{course_id}/rating",
            json={"stars": 5, "comment": "First note"},
        )
        assert first.status_code == 200, first.text
        assert first.json()["my_rating"] == {"stars": 5, "comment": "First note"}
        assert first.json()["can_rate"] is True
        assert first.json()["rating_average"] == 5.0
        assert first.json()["rating_count"] == 1

        second = client.put(
            f"/parents/{rater_id}/library/{course_id}/rating",
            json={"stars": 2, "comment": "  Second note  "},
        )
        assert second.status_code == 200, second.text
        body = second.json()
        assert body["my_rating"] == {"stars": 2, "comment": "Second note"}
        assert body["rating_average"] == 2.0
        assert body["rating_count"] == 1
        assert body["comments"] == []
        assert _rating_count(rater_id, course_id) == 1
        assert child_name not in second.text
        assert f"ZZ Other Child {token}" not in second.text
        assert "email" not in _keys(body)
        assert "student_id" not in _keys(body)
        assert "student_name" not in _keys(body)

        too_long = client.put(
            f"/parents/{rater_id}/library/{course_id}/rating",
            json={"stars": 1, "comment": "x" * 281},
        )
        assert too_long.status_code == 422, too_long.text
        assert _rating_count(rater_id, course_id) == 1
        kept = client.get(f"/parents/{rater_id}/library/{course_id}")
        assert kept.json()["my_rating"]["comment"] == "Second note"
        assert kept.json()["my_rating"]["stars"] == 2

        exact = client.put(
            f"/parents/{rater_id}/library/{course_id}/rating",
            json={"stars": 4, "comment": "y" * 280},
        )
        assert exact.status_code == 200, exact.text
        assert len(exact.json()["my_rating"]["comment"]) == 280

        other = client.put(
            f"/parents/{other_id}/library/{course_id}/rating",
            json={"stars": 5, "comment": "From the other parent"},
        )
        assert other.status_code == 200, other.text
        assert other.json()["my_rating"]["comment"] == "From the other parent"
        assert [item["parent_name"] for item in other.json()["comments"]] == [f"ZZ Rater {token}"]
        assert other.json()["comments"][0]["comment"] == "y" * 280
        assert "From the other parent" not in [item["comment"] for item in other.json()["comments"]]

        seen = client.get(f"/parents/{rater_id}/library/{course_id}")
        assert seen.status_code == 200, seen.text
        page = seen.json()
        assert page["rating_count"] == 2
        assert page["rating_average"] == 4.5
        assert page["my_rating"]["stars"] == 4
        assert [item["parent_name"] for item in page["comments"]] == [f"ZZ Other Rater {token}"]
        assert page["comments"][0]["stars"] == 5
        assert page["comments"][0]["comment"] == "From the other parent"
        assert "y" * 20 not in str(page["comments"])
        assert child_name not in seen.text
        assert "email" not in _keys(page)
        assert "upvotes_count" not in _keys(page)

        listed = client.get(f"/parents/{rater_id}/library", params={"q": token})
        row = next(item for item in listed.json()["courses"] if item["id"] == course_id)
        assert row["rating_average"] == 4.5
        assert row["rating_count"] == 2

        assert client.put(
            f"/parents/{rater_id}/library/{draft_id}/rating",
            json={"stars": 3, "comment": "Draft"},
        ).status_code == 404
        assert client.put(
            f"/parents/{rater_id}/library/{course_id}/rating",
            json={"stars": 0, "comment": "No"},
        ).status_code == 422
    finally:
        db.close()
        _drop(goal_ids, node_ids, [rater_id, other_id, maker_id], student_ids)


def test_a_session_starts_a_rating_and_a_test_child_does_not() -> None:
    token = uuid.uuid4().hex[:8]
    parent_id = _parent(f"ZZ Session Parent {token}")
    goal_ids: list[str] = []
    node_ids: list[str] = []
    student_ids: list[str] = []
    db = SessionLocal()
    try:
        child = Student(slug=f"zz-rate-session-{token}", display_name=f"ZZ Session Child {token}", is_test=False, age=10)
        tester = Student(slug=f"zz-rate-tester-{token}", display_name=f"ZZ Rate Tester {token}", is_test=True, age=10)
        node = KcNode(code=f"zz-rate-session-node-{token}", title="Session lesson")
        db.add_all([child, tester, node])
        db.flush()
        course = KcGoal(
            code=f"zz-rate-session-course-{token}",
            title=f"ZZ Session course {token}",
            audience="9-11",
            ready=True,
        )
        db.add(course)
        db.flush()
        db.add(ParentStudent(parent_id=uuid.UUID(parent_id), student_id=child.id))
        db.add(ParentStudent(parent_id=uuid.UUID(parent_id), student_id=tester.id))
        db.add(KcCourseRun(student_id=tester.id, goal_id=course.id))
        db.add(KcSession(student_id=tester.id, goal_id=course.id, kc_id=node.id, status="completed"))
        db.commit()
        course_id = str(course.id)
        goal_ids = [course_id]
        node_ids = [str(node.id)]
        student_ids = [str(child.id), str(tester.id)]

        blocked = client.put(
            f"/parents/{parent_id}/library/{course_id}/rating",
            json={"stars": 3, "comment": "Test only"},
        )
        assert blocked.status_code == 403, blocked.text
        opened = client.get(f"/parents/{parent_id}/library/{course_id}")
        assert opened.json()["can_rate"] is False
        assert f"ZZ Rate Tester {token}" not in opened.text

        db.add(KcSession(student_id=child.id, goal_id=course.id, kc_id=node.id, status="in_progress"))
        db.commit()
        allowed = client.put(
            f"/parents/{parent_id}/library/{course_id}/rating",
            json={"stars": 3, "comment": ""},
        )
        assert allowed.status_code == 200, allowed.text
        assert allowed.json()["can_rate"] is True
        assert allowed.json()["my_rating"] == {"stars": 3, "comment": ""}
        assert allowed.json()["rating_average"] == 3.0
        assert f"ZZ Session Child {token}" not in allowed.text
    finally:
        db.close()
        _drop(goal_ids, node_ids, [parent_id], student_ids)


def test_rating_sorts_unrated_last_and_four_and_up_keeps_the_rest_out() -> None:
    token = uuid.uuid4().hex[:8]
    parent_id = _parent(f"ZZ Sort Rater {token}")
    goal_ids: list[str] = []
    db = SessionLocal()
    try:
        none = KcGoal(code=f"zz-rate-sort-a-{token}", title=f"ZZ A {token}", audience="9-11", ready=True)
        low = KcGoal(code=f"zz-rate-sort-b-{token}", title=f"ZZ B {token}", audience="9-11", ready=True)
        mid = KcGoal(code=f"zz-rate-sort-c-{token}", title=f"ZZ C {token}", audience="9-11", ready=True)
        high = KcGoal(code=f"zz-rate-sort-d-{token}", title=f"ZZ D {token}", audience="9-11", ready=True)
        db.add_all([none, low, mid, high])
        db.flush()
        db.add(KcCourseRating(goal_id=low.id, parent_id=uuid.UUID(parent_id), stars=3, comment=""))
        db.add(KcCourseRating(goal_id=mid.id, parent_id=uuid.UUID(parent_id), stars=4, comment=""))
        db.add(KcCourseRating(goal_id=high.id, parent_id=uuid.UUID(parent_id), stars=5, comment=""))
        db.commit()
        goal_ids = [str(item.id) for item in (none, low, mid, high)]

        listed = client.get(f"/parents/{parent_id}/library", params={"q": token, "sort": "rating"})
        assert listed.status_code == 200, listed.text
        assert [item["title"] for item in listed.json()["courses"]] == [
            f"ZZ D {token}",
            f"ZZ C {token}",
            f"ZZ B {token}",
            f"ZZ A {token}",
        ]
        assert listed.json()["courses"][-1]["rating_average"] is None
        assert listed.json()["courses"][0]["rating_average"] == 5.0

        fours = client.get(f"/parents/{parent_id}/library", params={"q": token, "min_rating": 4})
        assert [item["title"] for item in fours.json()["courses"]] == [f"ZZ C {token}", f"ZZ D {token}"]
        assert client.get(f"/parents/{parent_id}/library", params={"min_rating": 3}).status_code == 422
    finally:
        db.close()
        _drop(goal_ids, [], [parent_id], [])
