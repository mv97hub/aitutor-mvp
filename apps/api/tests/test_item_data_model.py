"""Goals-format columns, course payloads, import and the closed session door."""

import json
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.database import SessionLocal, engine
from app.main import app
from app.models import KcGoal, KcSession, Student
from app.seed import seed
from app.studio import DELETE_PASSWORD
from app.token_usage import record_token_usage
from tests.test_kc import _wipe_zz
from tests.test_kc_course_io import _file
from tests.blocks_course import make_blocks_course

client = TestClient(app)

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "items_classical_conditioning.json"
OUTCOMES = [
    {"id": "o1", "text": "Explain how classical conditioning produces a learned response."},
    {"id": "o2", "text": "Tell classical conditioning apart from operant conditioning in a new example."},
    {"id": "o3", "text": "Predict how a conditioned response weakens and returns."},
]
OLD_COURSE_KEYS = {
    "id",
    "code",
    "title",
    "description",
    "audience",
    "kind",
    "minutes",
    "allowed_block_types",
    "intake",
    "brief",
    "standards",
    "ready",
    "history",
    "updated_at",
    "components",
    "patches",
}


def _drop(course_id: str) -> None:
    client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})


def _student_id() -> str:
    db = SessionLocal()
    try:
        seed(db)
        row = db.query(Student).filter(Student.slug == "iron-man").one()
        return str(row.id)
    finally:
        db.close()


def test_course_created_without_lesson_format_is_items() -> None:
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={"code": "zz-fmt-default", "title": "ZZ format default", "audience": "9-11", "kind": "mastery"},
    )
    assert created.status_code == 200, created.text
    try:
        body = created.json()
        assert body["lesson_format"] == "items"
        assert body["steering_mode"] == "tutor_proposes"
        db = SessionLocal()
        try:
            goal = db.get(KcGoal, uuid.UUID(body["id"]))
            assert goal is not None
            assert goal.lesson_format == "items"
            assert goal.steering_mode == "tutor_proposes"
        finally:
            db.close()
    finally:
        _drop(created.json()["id"])
        _wipe_zz()


def test_course_created_with_items_is_items() -> None:
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={
            "code": "zz-fmt-items",
            "title": "ZZ format items",
            "audience": "9-11",
            "kind": "mastery",
            "lesson_format": "items",
        },
    )
    assert created.status_code == 200, created.text
    try:
        assert created.json()["lesson_format"] == "items"
        assert created.json()["steering_mode"] == "tutor_proposes"
    finally:
        _drop(created.json()["id"])
        _wipe_zz()


def test_blocks_cannot_be_created() -> None:
    blocked = client.post(
        "/kc/courses",
        json={
            "code": "zz-fmt-blocks",
            "title": "ZZ format blocks",
            "audience": "9-11",
            "kind": "mastery",
            "lesson_format": "blocks",
        },
    )
    assert blocked.status_code == 422
    assert blocked.json()["detail"] == "New courses use learning goals."


def test_unknown_lesson_format_is_422() -> None:
    created = client.post(
        "/kc/courses",
        json={
            "code": "zz-fmt-bad",
            "title": "ZZ format bad",
            "audience": "9-11",
            "kind": "mastery",
            "lesson_format": "goals",
        },
    )
    assert created.status_code == 422


def test_course_out_for_a_blocks_course_keeps_old_keys_and_adds_four() -> None:
    _wipe_zz()
    created = make_blocks_course(code="zz-fmt-keys", title="ZZ format keys", audience="9-11", kind="mastery")
    assert created.status_code == 200, created.text
    try:
        body = created.json()
        assert OLD_COURSE_KEYS <= set(body)
        assert {"lesson_format", "steering_mode", "outcomes", "done_rule"} <= set(body)
        assert body["outcomes"] == []
        assert body["done_rule"] == {}
    finally:
        _drop(created.json()["id"])
        _wipe_zz()


def test_record_token_usage_accepts_score_and_rejects_unknown_kind() -> None:
    student_id = _student_id()
    code = f"zz-score-{uuid.uuid4().hex[:8]}"
    created = make_blocks_course(code=code, title="ZZ score usage", audience="9-11", kind="mastery")
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    try:
        pushed = client.post(
            f"/kc/courses/{course_id}/push",
            json={"components": [{"code": f"{code}-fact", "title": "Score fact"}]},
        )
        assert pushed.status_code == 200, pushed.text
        node_id = pushed.json()["components"][0]["id"]
        saved = client.put(
            f"/kc/nodes/{node_id}",
            json={
                "title": "Score fact",
                "outline": "How the fact works.",
                "core_truth": "The river is blue.",
                "rubric": ["Names the color."],
                "misconceptions": [],
                "prerequisite_codes": [],
                "encompasses_codes": [],
                "blocks": [
                    {
                        "id": "blk-1",
                        "type": "topic_goal",
                        "data": {"topic": "Score fact", "goal": "Explain the color."},
                    }
                ],
            },
        )
        assert saved.status_code == 200, saved.text
        assert client.post(f"/kc/courses/{course_id}/ready").status_code == 200
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": student_id, "course_id": course_id, "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        session_id = opened.json()["id"]
        db = SessionLocal()
        try:
            session = db.get(KcSession, uuid.UUID(session_id))
            assert session is not None
            row = record_token_usage(
                db,
                session,
                kind="score",
                model="gpt-4.1",
                input_tokens=12,
                output_tokens=4,
                cached_tokens=0,
            )
            db.commit()
            assert row.kind == "score"
            try:
                record_token_usage(
                    db,
                    session,
                    kind="other",
                    model="gpt-4.1",
                    input_tokens=1,
                    output_tokens=1,
                    cached_tokens=0,
                )
            except Exception as exc:
                assert getattr(exc, "status_code", None) == 422
            else:
                raise AssertionError("unknown kind was accepted")
        finally:
            db.close()
    finally:
        _drop(course_id)


def test_goals_course_export_import_round_trip_and_an_old_file_still_imports() -> None:
    _wipe_zz()
    spec = json.loads(FIXTURE.read_text())
    created = client.post(
        "/kc/courses",
        json={
            "code": "zz-goals-io",
            "title": "ZZ classical conditioning",
            "audience": "12-14",
            "kind": "mastery",
            "lesson_format": "items",
        },
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    try:
        pushed = client.post(
            f"/kc/courses/{course_id}/push",
            json={"components": [{"code": "zz-pavlov", "title": "Classical conditioning"}]},
        )
        assert pushed.status_code == 200, pushed.text
        node_id = pushed.json()["components"][0]["id"]
        db = SessionLocal()
        try:
            goal = db.get(KcGoal, uuid.UUID(course_id))
            assert goal is not None
            goal.outcomes = OUTCOMES
            goal.done_rule = {"version": 1, "core_min": 3}
            from app.models import KcNode

            node = db.get(KcNode, uuid.UUID(node_id))
            assert node is not None
            node.learning_spec = spec
            db.commit()
        finally:
            db.close()
        exported = client.get(f"/kc/courses/{course_id}/export").json()
        assert exported["course"]["lesson_format"] == "items"
        assert exported["course"]["goal_outcomes"] == OUTCOMES
        assert exported["course"]["done_rule"] == {"version": 1, "core_min": 3}
        assert "steering_mode" not in exported["course"]
        exported_spec = exported["units"][0]["components"][0]["learning_spec"]
        assert exported_spec["big_question"] == spec["big_question"]
        assert exported_spec["version"] == 2
        assert exported_spec["outcomes"][0]["text"] == spec["items"][0]["child_text"]
        assert "items" not in exported_spec
        _drop(course_id)
        imported = client.post("/kc/courses/import", json={"document": exported})
        assert imported.status_code == 200, imported.text
        again = imported.json()
        assert again["lesson_format"] == "items"
        assert again["outcomes"] == OUTCOMES
        assert again["done_rule"] == {"version": 1, "core_min": 3}
        assert again["steering_mode"] == "tutor_proposes"
        assert again["components"][0]["learning_spec"]["outcomes"][0]["id"] == "g1"
        _drop(again["id"])

        old_goals = {
            "schema": "KcCourseExportV1",
            "course": {
                "title": "ZZ old goals export",
                "code": "zz-goals-old",
                "grade_band": "12-14",
                "kind": "mastery",
                "lesson_format": "items",
                "goal_outcomes": OUTCOMES,
            },
            "units": [
                {
                    "title": "Components",
                    "summary": "",
                    "components": [
                        {
                            "code": "zz-pavlov-old",
                            "title": "Classical conditioning",
                            "learning_spec": spec,
                            "blocks": [],
                        }
                    ],
                }
            ],
        }
        old_imported = client.post("/kc/courses/import", json={"document": old_goals})
        assert old_imported.status_code == 200, old_imported.text
        old_body = old_imported.json()
        assert old_body["components"][0]["learning_spec"]["version"] == 2
        assert old_body["components"][0]["learning_spec"]["outcomes"][0]["text"] == spec["items"][0]["child_text"]
        _drop(old_body["id"])

        old = client.post("/kc/courses/import", json={"document": _file("zz-macro-old")})
        assert old.status_code == 200, old.text
        assert old.json()["lesson_format"] == "blocks"
        assert old.json()["components"][0]["blocks"][0]["type"] == "topic_goal"
        _drop(old.json()["id"])
    finally:
        _wipe_zz()


def test_opening_a_session_on_an_items_course_returns_422() -> None:
    student_id = _student_id()
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={
            "code": "zz-items-open",
            "title": "ZZ items open",
            "audience": "9-11",
            "kind": "mastery",
            "lesson_format": "items",
        },
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    try:
        pushed = client.post(
            f"/kc/courses/{course_id}/push",
            json={"components": [{"code": "zz-items-open-fact", "title": "Items fact"}]},
        )
        assert pushed.status_code == 200, pushed.text
        node_id = pushed.json()["components"][0]["id"]
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": student_id, "course_id": course_id, "kc_id": node_id},
        )
        assert opened.status_code == 422
        assert opened.json()["detail"] == "This course is not ready."
    finally:
        _drop(course_id)
        _wipe_zz()


def test_migration_columns_exist_on_the_local_database() -> None:
    schema = inspect(engine)
    goal_cols = {column["name"] for column in schema.get_columns("kc_goals")}
    node_cols = {column["name"] for column in schema.get_columns("kc_nodes")}
    session_cols = {column["name"] for column in schema.get_columns("kc_sessions")}
    assert {"lesson_format", "steering_mode", "outcomes", "done_rule"} <= goal_cols
    assert "learning_spec" in node_cols
    assert {"steering_mode", "item_state", "learner_model"} <= session_cols
    assert schema.has_table("kc_evidence")
