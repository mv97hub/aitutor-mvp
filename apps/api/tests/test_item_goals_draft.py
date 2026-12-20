"""Goals lesson drafting flags, empty push blocks, and grouped readiness. No live model call."""

from fastapi.testclient import TestClient

from app.item_spec import course_problem_groups, course_problems
from app.main import app
from tests.test_item_creator import OUTCOMES, _push, _spec
from tests.test_kc import _wipe_zz

client = TestClient(app)


def test_course_problem_groups_flatten_to_the_same_ready_list() -> None:
    nodes = [
        {"id": "n1", "title": "The bell", "learning_spec": {}},
        {"id": "n2", "title": "The food", "learning_spec": _spec()},
    ]
    goal = {"outcomes": OUTCOMES, "done_rule": {}}
    groups = course_problem_groups(goal, nodes)
    flat = course_problems(goal, nodes)
    rebuilt = [line for line in groups["course"] if not str(line).startswith("Outcome ")]
    for lesson in groups["lessons"]:
        for issue in lesson["problems"]:
            rebuilt.append(f"{lesson['title']}: {issue}")
    rebuilt.extend(line for line in groups["course"] if str(line).startswith("Outcome "))
    assert rebuilt == flat
    assert groups["lessons"][0]["id"] == "n1"
    assert groups["lessons"][0]["problems"]
    assert groups["lessons"][1]["problems"] == []


def test_push_leaves_goals_lessons_without_placeholder_blocks() -> None:
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={
            "code": "zz-goals-push",
            "title": "ZZ goals push",
            "audience": "12-14",
            "kind": "mastery",
            "lesson_format": "items",
        },
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    try:
        node_id = _push(course_id, "zz-goals-push-1", "Classical conditioning")
        detail = client.get(f"/kc/nodes/{node_id}").json()
        assert detail["blocks"] == []
        assert detail["learning_spec"] == {}
        build = client.get(f"/kc/courses/{course_id}/build").json()
        assert build["lessons"][0]["placeholder"] is False
        ready = client.get(f"/kc/courses/{course_id}/readiness")
        assert ready.status_code == 200, ready.text
        body = ready.json()
        assert body["lessons"][0]["id"] == node_id
        assert body["lessons"][0]["problems"]
        refused = client.post(f"/kc/courses/{course_id}/ready")
        assert refused.status_code == 422
        assert isinstance(refused.json()["detail"], list)
    finally:
        _wipe_zz()


def test_hand_edited_lessons_are_marked_and_a_model_store_clears_the_mark() -> None:
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={
            "code": "zz-goals-hand",
            "title": "ZZ goals hand",
            "audience": "12-14",
            "kind": "mastery",
            "lesson_format": "items",
        },
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    try:
        assert client.put(f"/kc/courses/{course_id}/outcomes", json={"outcomes": OUTCOMES}).status_code == 200
        node_id = _push(course_id, "zz-goals-hand-1", "Classical conditioning")
        empty = client.get(f"/kc/courses/{course_id}/goals-draft").json()
        assert empty["lessons"][0]["hand_edited"] is False
        saved = client.put(f"/kc/nodes/{node_id}/learning-spec", json={"learning_spec": _spec()})
        assert saved.status_code == 200, saved.text
        edited = client.get(f"/kc/courses/{course_id}/goals-draft").json()
        assert edited["lessons"][0]["hand_edited"] is True
        stored = client.post(f"/kc/nodes/{node_id}/lesson", json={"result": _spec()})
        assert stored.status_code == 200, stored.text
        drafted = client.get(f"/kc/courses/{course_id}/goals-draft").json()
        assert drafted["lessons"][0]["hand_edited"] is False
        assert drafted["lessons"][0]["written"] is True
        checked = client.get(f"/kc/nodes/{node_id}/goals-check").json()
        assert checked["problems"] == []
        assert checked["written"] is True
    finally:
        _wipe_zz()
