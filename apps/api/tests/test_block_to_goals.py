"""Stored block courses convert to learning goals and keep chat history."""

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.block_to_goals import spec_from_block_lesson
from app.database import SessionLocal
from app.item_spec import spec_problems
from app.kc_pipeline import CHECKS, INSTRUCTION_RULES, blueprint_bundle, review_bundle
from app.main import app
from app.models import KcGoal, KcMessage, KcNode, KcSession, Student
from app.studio import DELETE_PASSWORD
from tests.blocks_course import make_blocks_course
from tests.test_kc import _wipe_zz
from tests.test_kc_pipeline import _course, _drafted

client = TestClient(app)


def test_goals_planner_drops_block_era_structure() -> None:
    bundle = blueprint_bundle(course=_course(), brief="A brief about triangles.", model="gpt-4.1")
    prompt = bundle["system_prompt"]
    assert "Group components into units of 3 to 8" not in prompt
    assert "capstone" not in prompt
    assert "worked example" not in prompt
    assert "recipe" not in prompt.lower()
    assert "observable verbs" in INSTRUCTION_RULES
    blueprint, descriptions = _drafted()
    review = review_bundle(
        course=_course(),
        brief="A brief about triangles.",
        blueprint=blueprint,
        descriptions=descriptions,
        model="gpt-4.1",
    )
    assert list(CHECKS) == ["gaps", "overlap", "jumps", "reading_level"]
    for name in ("capstone", "outcomes"):
        assert name not in review["schema"]["properties"]["checks"]["items"]["properties"]["name"]["enum"]


def test_a_stored_block_course_converts_on_read_and_keeps_chat() -> None:
    _wipe_zz()
    created = make_blocks_course(code="zz-convert-blocks", title="ZZ convert blocks", audience="12-14", kind="mastery")
    course_id = created.json()["id"]
    db = SessionLocal()
    try:
        goal = db.get(KcGoal, course_id)
        assert goal is not None
        node = KcNode(
            code="zz-convert-blocks-idea",
            title="Angle sum",
            description="Triangles have a fixed angle sum. The child can find a missing angle.",
            core_truth="The angles in a triangle add to 180 degrees.",
            blocks=[
                {
                    "id": "blk_1",
                    "type": "topic_goal",
                    "data": {"topic": "Angle sum", "goal": "Find a missing angle"},
                }
            ],
        )
        db.add(node)
        db.flush()
        goal.target_kc_ids = [str(node.id)]
        goal.lesson_format = "blocks"
        goal.ready = True
        student = db.scalar(select(Student).limit(1))
        assert student is not None
        session = KcSession(
            student_id=student.id,
            goal_id=goal.id,
            kc_id=node.id,
            recipe="block_walk",
            status="in_progress",
        )
        db.add(session)
        db.flush()
        db.add(KcMessage(session_id=session.id, role="assistant", content="Welcome to angle sum.", seq=1))
        db.commit()
        node_id = str(node.id)
        session_id = str(session.id)
    finally:
        db.close()

    held = client.get(f"/kc/tutor/sessions/{session_id}")
    assert held.status_code == 200, held.text
    held_body = held.json()
    assert held_body["recipe"] == "item_walk"
    assert any(message.get("content") == "Welcome to angle sum." for message in held_body["messages"])

    opened = client.get(f"/kc/courses/{course_id}")
    assert opened.status_code == 200, opened.text
    body = opened.json()
    assert body["lesson_format"] == "items"
    lesson = body["components"][0]
    assert lesson["id"] == node_id
    assert lesson["blocks"] == []
    assert len(lesson["learning_spec"]["outcomes"]) >= 3
    assert spec_problems(lesson["learning_spec"], [], {}) == []

    db = SessionLocal()
    try:
        kept = db.get(KcMessage, db.scalar(select(KcMessage.id).where(KcMessage.session_id == session_id)))
        assert kept is not None
        assert kept.content == "Welcome to angle sum."
        stored = db.get(KcGoal, course_id)
        assert stored is not None
        assert stored.lesson_format == "items"
    finally:
        db.close()
        client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
        _wipe_zz()


def test_synthesized_spec_passes_readiness() -> None:
    node = KcNode(code="zz-spec", title="Fractions", description="A fraction names equal parts of a whole.")
    spec = spec_from_block_lesson(node, audience="9-11")
    assert spec_problems(spec, [], {}) == []
