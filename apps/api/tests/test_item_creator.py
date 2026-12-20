"""Goals drafting for the KC Course Creator. No live model call."""

import json
from copy import deepcopy
from pathlib import Path

from fastapi.testclient import TestClient

from app.item_creator import clean_goals_result, goals_bundle, goals_schema
from app.item_spec import done_rule_of
from app.kc_pipeline import blueprint_bundle
from app.main import app
from tests.test_kc import _wipe_zz
from tests.test_kc_pipeline import _course
from tests.test_parent_courses import _lesson_draft
from tests.blocks_course import make_blocks_course

client = TestClient(app)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "items_classical_conditioning.json"
OUTCOMES = [
    {"id": "o1", "text": "Explain how classical conditioning produces a learned response."},
    {"id": "o2", "text": "Tell classical conditioning apart from operant conditioning in a new example."},
    {"id": "o3", "text": "Predict how a conditioned response weakens and returns."},
]


def _spec() -> dict:
    return json.loads(FIXTURE.read_text())


def _strict(schema: object) -> None:
    if not isinstance(schema, dict):
        return
    if schema.get("type") == "object":
        assert schema.get("additionalProperties") is False
        properties = schema.get("properties") or {}
        assert set(schema.get("required") or []) == set(properties)
        for child in properties.values():
            _strict(child)
    if schema.get("type") == "array":
        _strict(schema.get("items"))


def test_goals_bundle_returns_the_three_keys_and_a_strict_schema() -> None:
    bundle = goals_bundle(
        course={"title": "Classical conditioning", "audience": "12-14", "brief": "A short brief."},
        node={"title": "The bell", "description": "Pavlov.", "prerequisites": [], "claims": []},
        outcomes=OUTCOMES,
        rule=done_rule_of({}),
        position="component 1 of 3",
        model="gpt-4.1",
    )
    assert set(bundle) >= {"system_prompt", "user_prompt", "schema"}
    assert "You write the learning goals" in bundle["system_prompt"]
    schema = goals_schema(["o1", "o2", "o3"], done_rule_of({}))
    _strict(schema)
    outcome_enum = schema["properties"]["items"]["items"]["properties"]["outcome_ids"]["items"]["enum"]
    assert outcome_enum == ["o1", "o2", "o3"]
    assert "material" not in schema["properties"]


def test_clean_goals_result_accepts_the_fixture_and_rejects_phase_one_failures() -> None:
    rule = done_rule_of({})
    assert clean_goals_result(_spec(), OUTCOMES, rule)["items"][0]["id"] == "g1"
    cases = []
    two = _spec()
    two["items"] = two["items"][:2]
    cases.append(two)
    understand = _spec()
    understand["items"][0]["statement"] = "Understand the four parts of classical conditioning in an example."
    cases.append(understand)
    no_check = _spec()
    no_check["items"][0]["success"]["checks"] = []
    cases.append(no_check)
    unknown = _spec()
    unknown["items"][0]["outcome_ids"] = ["o9"]
    cases.append(unknown)
    bad_index = _spec()
    bad_index["fixed_check"]["answer_index"] = 9
    cases.append(bad_index)
    for spec in cases:
        try:
            clean_goals_result(spec, OUTCOMES, rule)
        except ValueError as exc:
            assert str(exc)
        else:
            raise AssertionError("a failing spec was accepted")


def test_blueprint_prompt_stays_the_same_for_blocks_and_gains_a_sentence_for_goals() -> None:
    before = blueprint_bundle(course=_course(), brief="A brief about triangles.", model="gpt-4.1")
    blocks = blueprint_bundle(
        course={**_course(), "lesson_format": "blocks"},
        brief="A brief about triangles.",
        model="gpt-4.1",
    )
    goals = blueprint_bundle(
        course={**_course(), "lesson_format": "items"},
        brief="A brief about triangles.",
        model="gpt-4.1",
    )
    assert blocks["user_prompt"] == before["user_prompt"] == "Plan the course blueprint."
    assert blocks["system_prompt"] == before["system_prompt"]
    assert goals["user_prompt"].endswith("Return three to six course outcomes.")
    assert goals["system_prompt"] == before["system_prompt"]


def _push(course_id: str, code: str, title: str) -> str:
    pushed = client.post(f"/kc/courses/{course_id}/push", json={"components": [{"code": code, "title": title}]})
    assert pushed.status_code == 200, pushed.text
    return pushed.json()["components"][0]["id"]


def test_store_lesson_on_a_goals_course_and_a_blocks_course() -> None:
    _wipe_zz()
    goals = client.post(
        "/kc/courses",
        json={"code": "zz-goals-lesson", "title": "ZZ goals lesson", "audience": "12-14", "kind": "mastery", "lesson_format": "items"},
    )
    assert goals.status_code == 200, goals.text
    goals_id = goals.json()["id"]
    blocks = make_blocks_course(code="zz-blocks-lesson", title="ZZ blocks lesson", audience="12-14", kind="mastery")
    assert blocks.status_code == 200, blocks.text
    try:
        saved_outcomes = client.put(f"/kc/courses/{goals_id}/outcomes", json={"outcomes": OUTCOMES})
        assert saved_outcomes.status_code == 200, saved_outcomes.text
        five = OUTCOMES + [
            {"id": "o4", "text": "Give one classroom example of pairing."},
            {"id": "o5", "text": "Say what happens when the pairing stops."},
        ]
        assert client.put(f"/kc/courses/{goals_id}/outcomes", json={"outcomes": five}).status_code == 200
        trimmed = client.put(f"/kc/courses/{goals_id}/outcomes", json={"outcomes": OUTCOMES})
        assert trimmed.status_code == 200, trimmed.text
        assert [item["id"] for item in trimmed.json()["outcomes"]] == ["o1", "o2", "o3"]
        node_id = _push(goals_id, "zz-goals-lesson-1", "Classical conditioning")
        stored = client.post(f"/kc/nodes/{node_id}/lesson", json={"result": _spec()})
        assert stored.status_code == 200, stored.text
        assert stored.json()["written"] is True
        detail = client.get(f"/kc/nodes/{node_id}").json()
        assert detail["learning_spec"]["items"][0]["id"] == "g1"
        assert detail["blocks"] == []
        from app.database import SessionLocal
        from app.models import KcNode
        from uuid import UUID

        db = SessionLocal()
        try:
            node = db.get(KcNode, UUID(node_id))
            assert node is not None
            assert [claim["id"] for claim in node.mastery_spec["claims"]] == ["g1", "g2", "g3"]
        finally:
            db.close()

        block_node = _push(blocks.json()["id"], "zz-blocks-lesson-1", "The river")
        clean = client.post(
            f"/kc/nodes/{block_node}/lesson",
            json={
                "result": _lesson_draft(
                    blocks=[{"id": "blk_color", "type": "topic_goal", "data": {"topic": "color", "goal": "Recall the color"}}]
                )
            },
        )
        assert clean.status_code == 200, clean.text
        assert clean.json()["written"] is True
        block_detail = client.get(f"/kc/nodes/{block_node}").json()
        assert block_detail["blocks"][0]["type"] == "topic_goal"
        assert block_detail["learning_spec"] == {}
    finally:
        _wipe_zz()


def test_a_covered_goals_course_can_be_marked_ready_and_an_uncovered_one_cannot() -> None:
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={"code": "zz-goals-ready", "title": "ZZ goals ready", "audience": "12-14", "kind": "mastery", "lesson_format": "items"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    try:
        assert client.put(f"/kc/courses/{course_id}/outcomes", json={"outcomes": OUTCOMES}).status_code == 200
        node_id = _push(course_id, "zz-goals-ready-1", "Classical conditioning")
        assert client.post(f"/kc/nodes/{node_id}/lesson", json={"result": _spec()}).status_code == 200
        ready = client.post(f"/kc/courses/{course_id}/ready")
        assert ready.status_code == 200, ready.text
        assert ready.json()["ready"] is True

        uncovered = deepcopy(_spec())
        for item in uncovered["items"]:
            item["outcome_ids"] = ["o1"]
        uncovered["items"][1]["outcome_ids"] = ["o1", "o2"]
        assert client.put(f"/kc/nodes/{node_id}/learning-spec", json={"learning_spec": uncovered}).status_code == 200
        refused = client.post(f"/kc/courses/{course_id}/ready")
        assert refused.status_code == 422
        assert any("o3" in str(item) for item in refused.json()["detail"])
    finally:
        _wipe_zz()
