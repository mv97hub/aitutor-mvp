"""The parent Course Library. No model is called.

A draft stays off the catalog. Search matches a title and a parent's name.
An age filter uses the stored audience. Page 2 skips the first 50.
"""

import uuid
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.database import SessionLocal
from app.main import app
from app.models import KcCourseRun, KcGoal, KcNode, Parent, Student

client = TestClient(app)


def _parent(name: str | None = None) -> str:
    created = client.post("/parents", json={"name": name or f"ZZ Library Parent {uuid.uuid4().hex[:6]}"})
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _drop(goal_ids: list[str], node_ids: list[str], parent_ids: list[str], student_ids: list[str]) -> None:
    db = SessionLocal()
    try:
        if goal_ids:
            db.execute(delete(KcGoal).where(KcGoal.id.in_([uuid.UUID(item) for item in goal_ids])))
        if node_ids:
            db.execute(delete(KcNode).where(KcNode.id.in_([uuid.UUID(item) for item in node_ids])))
        if student_ids:
            db.execute(delete(Student).where(Student.id.in_([uuid.UUID(item) for item in student_ids])))
        if parent_ids:
            db.execute(delete(Parent).where(Parent.id.in_([uuid.UUID(item) for item in parent_ids])))
        db.commit()
    finally:
        db.close()


def _goal(**values) -> KcGoal:
    goal = KcGoal(**values)
    return goal


def test_library_hides_drafts_and_filters_ready_courses() -> None:
    token = uuid.uuid4().hex[:8]
    parent_id = _parent(f"ZZ Maker {token}")
    other_id = _parent(f"ZZ Other {token}")
    goal_ids: list[str] = []
    node_ids: list[str] = []
    db = SessionLocal()
    try:
        draft = _goal(
            code=f"zz-lib-draft-{token}",
            title=f"ZZ Draft {token}",
            description="Still a draft.",
            audience="9-11",
            ready=False,
            created_by_parent_id=uuid.UUID(parent_id),
        )
        quiet = _goal(
            code=f"zz-lib-quiet-{token}",
            title=f"ZZ Quiet rivers {token}",
            description="A published course about rivers.",
            audience="6-8",
            ready=True,
            published_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
            created_by_parent_id=uuid.UUID(parent_id),
        )
        volcano = _goal(
            code=f"zz-lib-volcano-{token}",
            title=f"ZZ Mountains {token}",
            description=f"How a volcano works {token}.",
            audience="15-17",
            ready=True,
            published_at=datetime(2026, 6, 1, tzinfo=timezone.utc),
            created_by_parent_id=uuid.UUID(other_id),
        )
        kinder = _goal(
            code=f"zz-lib-kinder-{token}",
            title=f"ZZ Included maps {token}",
            description="Reading a map.",
            audience="9-11",
            ready=True,
            catalog_tier="core",
        )
        not_live = _goal(
            code=f"zz-lib-offline-{token}",
            title=f"ZZ Not live {token}",
            audience="9-11",
            ready=False,
            published_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
            created_by_parent_id=uuid.UUID(parent_id),
        )
        undated = _goal(
            code=f"zz-lib-undated-{token}",
            title=f"ZZ Undated {token}",
            audience="9-11",
            ready=True,
        )
        db.add_all([draft, quiet, volcano, kinder, not_live, undated])
        db.commit()
        goal_ids = [str(item.id) for item in (draft, quiet, volcano, kinder, not_live, undated)]

        listed = client.get(f"/parents/{parent_id}/library", params={"q": token})
        assert listed.status_code == 200, listed.text
        body = listed.json()
        titles = [item["title"] for item in body["courses"]]
        assert f"ZZ Draft {token}" not in titles
        assert f"ZZ Not live {token}" not in titles
        assert f"ZZ Quiet rivers {token}" in titles
        assert f"ZZ Mountains {token}" in titles
        assert f"ZZ Included maps {token}" in titles
        assert body["page_size"] == 50
        quiet_row = next(item for item in body["courses"] if item["title"] == f"ZZ Quiet rivers {token}")
        assert quiet_row["yours"] is True
        assert quiet_row["maker_name"] == f"ZZ Maker {token}"
        assert quiet_row["audience"] == "6-8"
        assert quiet_row["lesson_count"] == 0
        assert quiet_row["rating_average"] is None
        assert quiet_row["rating_count"] is None
        assert quiet_row["starts"] == 0
        assert quiet_row["finished"] == 0
        kinder_row = next(item for item in body["courses"] if item["id"] == str(kinder.id))
        assert kinder_row["maker_name"] == "Kinder Computers"
        assert kinder_row["yours"] is False

        by_name = client.get(f"/parents/{parent_id}/library", params={"q": f"zz maker {token}"})
        assert [item["id"] for item in by_name.json()["courses"]] == [str(quiet.id)]

        by_title = client.get(f"/parents/{parent_id}/library", params={"q": f"quiet rivers {token}"})
        assert [item["id"] for item in by_title.json()["courses"]] == [str(quiet.id)]

        by_description = client.get(f"/parents/{parent_id}/library", params={"q": f"volcano works {token}"})
        assert [item["id"] for item in by_description.json()["courses"]] == [str(volcano.id)]

        ages = client.get(f"/parents/{parent_id}/library", params={"q": token, "audience": "6-8"})
        assert [item["id"] for item in ages.json()["courses"]] == [str(quiet.id)]
        both = client.get(
            f"/parents/{parent_id}/library",
            params=[("q", token), ("audience", "6-8"), ("audience", "15-17")],
        )
        assert {item["id"] for item in both.json()["courses"]} == {str(quiet.id), str(volcano.id)}

        parents_only = client.get(f"/parents/{parent_id}/library", params={"q": token, "maker": "parents"})
        assert str(kinder.id) not in {item["id"] for item in parents_only.json()["courses"]}
        assert str(quiet.id) in {item["id"] for item in parents_only.json()["courses"]}
        kinder_ids: set[str] = set()
        kinder_page = 1
        while kinder_page < 20:
            kinder_only = client.get(
                f"/parents/{parent_id}/library",
                params={"q": "kinder", "maker": "kinder", "page": kinder_page},
            )
            assert kinder_only.status_code == 200, kinder_only.text
            found = kinder_only.json()["courses"]
            kinder_ids.update(item["id"] for item in found)
            if not found or kinder_page * kinder_only.json()["page_size"] >= kinder_only.json()["total"]:
                break
            kinder_page += 1
        assert str(kinder.id) in kinder_ids
        assert str(quiet.id) not in kinder_ids

        newest = client.get(f"/parents/{parent_id}/library", params={"q": token, "sort": "newest"})
        newest_ids = [item["id"] for item in newest.json()["courses"]]
        assert newest_ids.index(str(volcano.id)) < newest_ids.index(str(quiet.id))
        assert newest_ids[-1] == str(undated.id)

        own = client.get(f"/parents/{parent_id}/courses")
        assert str(volcano.id) not in {item["id"] for item in own.json()}
        assert str(draft.id) in {item["id"] for item in own.json()}

        missing = client.get(f"/parents/{uuid.uuid4()}/library")
        assert missing.status_code == 404
        assert client.get(f"/parents/{parent_id}/library", params={"audience": "3-5"}).status_code == 422
        assert client.get(f"/parents/{parent_id}/library", params={"page": 0}).status_code == 422
    finally:
        db.close()
        _drop(goal_ids, node_ids, [parent_id, other_id], [])


def test_library_page_two_skips_the_first_fifty() -> None:
    token = uuid.uuid4().hex[:8]
    parent_id = _parent()
    goal_ids: list[str] = []
    db = SessionLocal()
    try:
        rows = []
        for number in range(51):
            rows.append(
                KcGoal(
                    code=f"zz-lib-page-{token}-{number:02d}",
                    title=f"ZZ Page {token} {number:02d}",
                    audience="9-11",
                    ready=True,
                )
            )
        draft = KcGoal(code=f"zz-lib-page-draft-{token}", title=f"ZZ Page {token} draft", ready=False)
        db.add_all([*rows, draft])
        db.commit()
        goal_ids = [str(item.id) for item in (*rows, draft)]
        page1 = client.get(f"/parents/{parent_id}/library", params={"q": f"ZZ Page {token}", "page": 1})
        page2 = client.get(f"/parents/{parent_id}/library", params={"q": f"ZZ Page {token}", "page": 2})
        assert page1.status_code == 200, page1.text
        assert page1.json()["total"] == 51
        assert len(page1.json()["courses"]) == 50
        assert page2.json()["total"] == 51
        assert [item["title"] for item in page2.json()["courses"]] == [f"ZZ Page {token} 50"]
        first_ids = {item["id"] for item in page1.json()["courses"]}
        assert page2.json()["courses"][0]["id"] not in first_ids
        assert page1.json()["courses"][0]["title"] == f"ZZ Page {token} 00"
    finally:
        db.close()
        _drop(goal_ids, [], [parent_id], [])


def test_library_course_lists_lessons_and_hides_a_draft() -> None:
    token = uuid.uuid4().hex[:8]
    parent_id = _parent(f"ZZ Author {token}")
    goal_ids: list[str] = []
    node_ids: list[str] = []
    student_ids: list[str] = []
    db = SessionLocal()
    try:
        first = KcNode(
            code=f"zz-lib-parts-{token}",
            title="Parts of a whole",
            mastery_spec={"archetype": "procedural_conceptual"},
            learning_spec={
                "outcomes": [
                    {"id": "a1", "text": "Name the parts of a whole.", "success": {"line": "A secret answer."}},
                    {"id": "a2", "text": "Compare two parts.", "success": {"line": "Do not show this."}},
                    {"id": "a3", "text": "Use the parts in a new picture."},
                ]
            },
        )
        second = KcNode(
            code=f"zz-lib-equal-{token}",
            title="Equal fractions",
            mastery_spec={"archetype": "factual_terminological"},
            learning_spec={"outcomes": [{"id": "b1", "text": "Say when two fractions are equal."}]},
        )
        child_name = f"ZZ Secret Child {token}"
        test_child = Student(slug=f"zz-lib-test-{token}", display_name=child_name, is_test=True, age=10)
        real_child = Student(slug=f"zz-lib-real-{token}", display_name=f"ZZ Real Child {token}", is_test=False, age=10)
        db.add_all([first, second, test_child, real_child])
        db.flush()
        goal = KcGoal(
            code=f"zz-lib-course-{token}",
            title=f"ZZ Fractions {token}",
            description="Compare two fractions.",
            audience="9-11",
            ready=True,
            published_at=datetime(2026, 11, 28, 15, 0, tzinfo=timezone.utc),
            created_by_parent_id=uuid.UUID(parent_id),
            target_kc_ids=[str(first.id), str(second.id)],
            blueprint={
                "units": [
                    {
                        "title": "What a fraction means",
                        "components": [{"code": first.code, "title": first.title}],
                    }
                ]
            },
        )
        draft = KcGoal(
            code=f"zz-lib-course-draft-{token}",
            title=f"ZZ Draft course {token}",
            ready=False,
            created_by_parent_id=uuid.UUID(parent_id),
        )
        db.add_all([goal, draft])
        db.flush()
        db.add(KcCourseRun(student_id=test_child.id, goal_id=goal.id))
        db.commit()
        goal_ids = [str(goal.id), str(draft.id)]
        node_ids = [str(first.id), str(second.id)]
        student_ids = [str(test_child.id), str(real_child.id)]

        opened = client.get(f"/parents/{parent_id}/library/{goal.id}")
        assert opened.status_code == 200, opened.text
        body = opened.json()
        assert body["title"] == f"ZZ Fractions {token}"
        assert body["description"] == "Compare two fractions."
        assert body["yours"] is True
        assert body["included"] is False
        assert body["maker_name"] == f"ZZ Author {token}"
        assert body["lesson_count"] == 2
        assert body["starts"] == 0
        assert body["finished"] == 0
        assert body["completion_sentence"] == "No one has started this yet."
        assert body["rating_average"] is None
        assert len(body["units"]) == 2
        assert body["units"][0]["title"] == "What a fraction means"
        assert [lesson["title"] for lesson in body["units"][0]["lessons"]] == ["Parts of a whole"]
        lesson = body["units"][0]["lessons"][0]
        assert lesson["lesson_type"] == "procedural_conceptual"
        assert [item["type"] for item in lesson["activities"]] == ["outcome", "outcome", "outcome"]
        assert [item["title"] for item in lesson["activities"]] == [
            "Name the parts of a whole.",
            "Compare two parts.",
            "Use the parts in a new picture.",
        ]
        assert "secret answer" not in opened.text.lower()
        assert "do not show this" not in opened.text.lower()
        assert [lesson["title"] for lesson in body["units"][1]["lessons"]] == ["Equal fractions"]
        assert child_name not in opened.text
        assert "email" not in _keys(body)

        assert client.get(f"/parents/{parent_id}/library/{draft.id}").status_code == 404
        assert client.get(f"/parents/{parent_id}/library/{uuid.uuid4()}").status_code == 404

        db.add(KcCourseRun(student_id=real_child.id, goal_id=goal.id))
        db.commit()
        again = client.get(f"/parents/{parent_id}/library/{goal.id}")
        assert again.json()["starts"] == 1
        assert again.json()["finished"] == 0
        assert again.json()["completion_sentence"] == "0 of 1 start finished"
        assert f"ZZ Real Child {token}" not in again.text
    finally:
        db.close()
        _drop(goal_ids, node_ids, [parent_id], student_ids)


def _keys(value: object) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            found.add(str(key))
            found |= _keys(item)
    elif isinstance(value, list):
        for item in value:
            found |= _keys(item)
    return found
