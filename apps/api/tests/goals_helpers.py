"""Shared setup for goals lesson tests."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import delete, or_, select

from app.database import SessionLocal
from app.kc import course_out, create_course
from app.main import app
from app.models import (
    KcCreatorMessage,
    KcEdge,
    KcGoal,
    KcMessage,
    KcModelPrompt,
    KcNode,
    KcSession,
    KcState,
    Student,
)
from app.seed import seed

client = TestClient(app)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "items_classical_conditioning.json"
OUTCOMES = [
    {"id": "o1", "text": "Explain how classical conditioning produces a learned response."},
    {"id": "o2", "text": "Tell classical conditioning apart from operant conditioning in a new example."},
    {"id": "o3", "text": "Predict how a conditioned response weakens and returns."},
]
KEY_ITEMS = [
    "Unconditioned stimulus and response",
    "Conditioned stimulus and response",
    "Pairing a signal with the unconditioned stimulus",
]


class CourseBody(dict):
    """A course payload that still answers like the old create response."""

    status_code = 200
    text = ""

    def json(self) -> dict:
        return dict(self)


def goals_spec() -> dict:
    spec = json.loads(FIXTURE.read_text())
    spec["key_items"] = [
        {
            "text": text,
            "basic": f"The high-level picture of {text}.",
            "deeper": f"How {text} connects to the rest of the lesson.",
            "expert": f"The limits of {text} and a second reading a careful reader can defend.",
        }
        for text in KEY_ITEMS
    ]
    for item in spec["outcomes"]:
        line = str((item.get("success") or {}).get("line") or "").strip()
        item["basic"] = line or "The high-level picture of this outcome is clear."
        item["deeper"] = "The child can say how the parts of this outcome cause the result."
        item["expert"] = "The child can weigh two readings of this outcome a careful reader can defend."
    return spec


def _wipe_zz() -> None:
    db = SessionLocal()
    try:
        goals = list(db.scalars(select(KcGoal).where(KcGoal.code.like("zz%"))))
        goal_ids = [goal.id for goal in goals]
        node_ids = list(db.scalars(select(KcNode.id).where(KcNode.code.like("zz-%"))))
        session_ids = []
        if goal_ids:
            session_ids.extend(db.scalars(select(KcSession.id).where(KcSession.goal_id.in_(goal_ids))))
        if node_ids:
            session_ids.extend(db.scalars(select(KcSession.id).where(KcSession.kc_id.in_(node_ids))))
        session_ids = list(set(session_ids))
        if session_ids:
            db.execute(delete(KcModelPrompt).where(KcModelPrompt.session_id.in_(session_ids)))
            db.execute(delete(KcMessage).where(KcMessage.session_id.in_(session_ids)))
            db.execute(delete(KcSession).where(KcSession.id.in_(session_ids)))
        if node_ids:
            db.execute(delete(KcCreatorMessage).where(KcCreatorMessage.node_id.in_(node_ids)))
        if goal_ids:
            db.execute(delete(KcGoal).where(KcGoal.id.in_(goal_ids)))
        if node_ids:
            db.execute(delete(KcEdge).where(or_(KcEdge.from_kc.in_(node_ids), KcEdge.to_kc.in_(node_ids))))
            db.execute(delete(KcState).where(KcState.kc_id.in_(node_ids)))
            db.execute(delete(KcNode).where(KcNode.id.in_(node_ids)))
        db.commit()
    finally:
        db.close()


def _storm() -> Student:
    db = SessionLocal()
    try:
        seed(db)
        student = db.scalar(select(Student).where(Student.slug == "storm"))
        assert student is not None
        return student
    finally:
        db.close()


def _clear_progress(student_id) -> None:
    db = SessionLocal()
    try:
        session_ids = list(db.scalars(select(KcSession.id).where(KcSession.student_id == student_id)))
        if session_ids:
            db.execute(delete(KcModelPrompt).where(KcModelPrompt.session_id.in_(session_ids)))
            db.execute(delete(KcMessage).where(KcMessage.session_id.in_(session_ids)))
            db.execute(delete(KcSession).where(KcSession.id.in_(session_ids)))
        db.execute(delete(KcState).where(KcState.student_id == student_id))
        db.commit()
    finally:
        db.close()


def make_goals_course(
    *,
    title: str,
    description: str = "",
    audience: str = "12-14",
    kind: str = "mastery",
    minutes: int | None = None,
    code: str | None = None,
    intake: dict | None = None,
    lesson_format: str = "items",
    allowed_block_types: list[str] | None = None,
) -> CourseBody:
    del allowed_block_types
    db = SessionLocal()
    try:
        goal = create_course(
            db,
            title=title,
            description=description,
            audience=audience,
            kind=kind,
            minutes=minutes,
            code=code,
            intake=intake,
            lesson_format=lesson_format,
        )
        db.commit()
        db.refresh(goal)
        return CourseBody(course_out(db, goal))
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def store_goals(node_id: str) -> dict:
    stored = client.post(f"/kc/nodes/{node_id}/lesson", json={"result": goals_spec()})
    assert stored.status_code == 200, stored.text
    return stored.json()


def ready_one_lesson(
    *,
    code: str,
    title: str,
    description: str = "",
    audience: str = "9-11",
    kind: str = "mastery",
    minutes: int | None = None,
    component_title: str = "The lesson",
) -> tuple[str, str]:
    created = make_goals_course(
        code=code,
        title=title,
        description=description,
        audience=audience,
        kind=kind,
        minutes=minutes,
    )
    course_id = created.json()["id"]
    assert client.put(f"/kc/courses/{course_id}/outcomes", json={"outcomes": OUTCOMES}).status_code == 200
    pushed = client.post(
        f"/kc/courses/{course_id}/push",
        json={"components": [{"code": f"{code}-lesson", "title": component_title}]},
    )
    assert pushed.status_code == 200, pushed.text
    node_id = pushed.json()["components"][0]["id"]
    store_goals(node_id)
    ready = client.post(f"/kc/courses/{course_id}/ready")
    assert ready.status_code == 200, ready.text
    return course_id, node_id


def goals_revision(session_id: str) -> int:
    current = client.get(f"/kc/tutor/sessions/{session_id}")
    assert current.status_code == 200, current.text
    return int(current.json()["revision"])


def goals_speak(session_id: str, content: str = "Hello. What do you already think?") -> dict:
    spoken = client.post(f"/kc/tutor/sessions/{session_id}/speech", json={"content": content})
    assert spoken.status_code == 200, spoken.text
    return spoken.json()


def goals_turn(session_id: str, answer: str, turn_id: str, **extra) -> dict:
    turned = client.post(
        f"/kc/tutor/sessions/{session_id}/turn",
        json={"answer": answer, "turn_id": turn_id, "revision": goals_revision(session_id), **extra},
    )
    assert turned.status_code == 200, turned.text
    return turned.json()


def goals_decide(session_id: str, turn_id: str, reply: str, item_decision: dict | None = None) -> dict:
    decided = client.post(
        f"/kc/tutor/sessions/{session_id}/decision",
        json={
            "reply": reply,
            "decision": "stay",
            "turn_id": turn_id,
            "item_decision": item_decision or {"reply": reply},
        },
    )
    assert decided.status_code == 200, decided.text
    return decided.json()


def finish_goals_known(session_id: str) -> dict:
    goals_speak(session_id)
    turns = (
        ("g1", [True, True], "The food is the unconditioned stimulus because it causes watering with no learning, and the bell becomes the conditioned stimulus after pairing until the watering happens to the bell alone.", "conditioned stimulus"),
        ("g2", [True, True], "The bell is paired with food until the dog salivates when it hears the bell alone.", "paired with food"),
        ("g3", [True], "If the bell keeps ringing and dinner never comes, the watering weakens because the signal no longer predicts food.", "watering weakens"),
    )
    decided = None
    for index, (goal, checks_met, child, quote) in enumerate(turns, start=1):
        turn_id = f"known-{index}"
        goals_turn(session_id, child, turn_id)
        decided = goals_decide(
            session_id,
            turn_id,
            "Say a little more if you want.",
            {
                "reply": "Say a little more if you want.",
                "move": "chat",
                "seen": {
                    "goals": [
                        {
                            "item_id": goal,
                            "checks_met": checks_met,
                            "own_words_met": True,
                            "quote": quote,
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ]
                },
            },
        )
    assert decided is not None
    finished = client.post(
        f"/kc/tutor/sessions/{session_id}/items/finish",
        json={"revision": decided["revision"]},
    )
    assert finished.status_code == 200, finished.text
    return finished.json()
