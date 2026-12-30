"""AI Test Children can open a goals lesson. No live model call."""

from uuid import UUID

from app.database import SessionLocal
from app.harness import answer_key, claim_chat, create_run, delete_run, add_starter_set, ensure_fixture
from app.harness_checks import automatic_checks
from app.harness_compare import compare_runs, lesson_shape, summarize_run
from app.models import HarnessChat, HarnessRun, HarnessTurn, KcSession
from tests.test_item_loop import _ready, _speak
from tests.goals_helpers import _wipe_zz


def test_goals_lesson_leak_words_are_caught() -> None:
    leaked = automatic_checks(
        [{"intent": "answer_right", "child_text": "the bell", "tutor_reply": "Look at item g1 and the rubric."}],
        ended_how="completed",
        response_length="balanced",
    )
    assert leaked["leaks"] == [0]
    clean = automatic_checks(
        [{"intent": "answer_right", "child_text": "the bell", "tutor_reply": "Name the four parts of this goal."}],
        ended_how="completed",
        response_length="balanced",
    )
    assert clean["leaks"] == []


def test_lesson_shape_keeps_outcomes_key_items_and_depth() -> None:
    shape = lesson_shape({
        "finish_depth": "deeper",
        "outcomes": [{
            "id": "g1",
            "text": "Name the four parts.",
            "basic": "The high-level picture is clear.",
            "deeper": "The child can say how the parts cause the result.",
            "expert": "The child can weigh two readings.",
        }],
        "key_items": [{
            "text": "Conditioned stimulus",
            "basic": "The high-level picture of the signal.",
            "deeper": "How the signal connects.",
            "expert": "The limits of the signal.",
        }],
    })
    assert shape["finish_depth"] == "deeper"
    assert shape["outcomes"][0]["basic"]
    assert shape["key_items"][0]["expert"]


def test_ai_test_children_can_open_a_goals_lesson() -> None:
    _wipe_zz()
    course_id, node_id = _ready("zz-harness-goals")
    db = SessionLocal()
    run_id = None
    try:
        personas = add_starter_set(db)
        run = create_run(
            db,
            {
                "course_ids": [course_id],
                "persona_ids": [str(personas[0]["id"])],
                "tutor_models": ["gpt-4.1"],
                "iterations": 1,
            },
        )
        run_id = run["id"]
        db.commit()
        claimed = claim_chat(db, UUID(str(run_id)))
        db.commit()
        assert claimed is not None
        session = db.get(KcSession, UUID(claimed["session"]["id"]))
        assert session is not None
        assert session.recipe == "item_walk"
        _speak(str(session.id))
        key = answer_key(db, UUID(str(claimed["id"])))
        assert key["lesson_format"] == "items"
        assert key["finish_depth"] in {"basic", "deeper", "expert"}
        assert key["key_items"]
        assert key["goals"]
        assert "place" in key
        measured = summarize_run(db, UUID(str(run_id)))
        assert measured["chats"] == 1
        assert measured["lesson_shape"]["key_items"]
        assert measured["lesson_shape"]["outcomes"]
    finally:
        if run_id is not None:
            delete_run(db, UUID(str(run_id)))
            db.commit()
        db.close()
        _wipe_zz()


def test_compare_runs_reports_cost_and_speed_fields() -> None:
    _wipe_zz()
    course_id, _node_id = _ready("zz-harness-compare")
    db = SessionLocal()
    goals_id = None
    block_id = None
    try:
        personas = add_starter_set(db)
        goals = create_run(
            db,
            {
                "course_ids": [course_id],
                "persona_ids": [str(personas[0]["id"])],
                "tutor_models": ["gpt-4.1"],
                "iterations": 1,
            },
        )
        goals_id = goals["id"]
        fixture = ensure_fixture(db)
        blocks = create_run(
            db,
            {
                "course_ids": [str(fixture["id"])],
                "persona_ids": [str(personas[0]["id"])],
                "tutor_models": ["gpt-4.1"],
                "iterations": 1,
            },
        )
        block_id = blocks["id"]
        claimed = claim_chat(db, UUID(str(goals_id)))
        db.commit()
        goals_chat = db.get(HarnessChat, UUID(str(claimed["id"])))
        block_chat = db.get(HarnessChat, UUID(str(blocks["chat_rows"][0]["id"])))
        assert goals_chat is not None and block_chat is not None
        goals_chat.cost_usd = "0.12"
        goals_chat.turn_count = 6
        goals_chat.ended_how = "completed"
        goals_chat.status = "completed"
        block_chat.cost_usd = "0.08"
        block_chat.turn_count = 5
        block_chat.ended_how = "completed"
        block_chat.status = "completed"
        db.add(HarnessTurn(
            chat_id=goals_chat.id, seq=1, intent="answer_right", child_text="food",
            elapsed_ms=1800, session_after={"tutor_reply": "Yes.", "place": "goals:deeper"},
        ))
        db.add(HarnessTurn(
            chat_id=block_chat.id, seq=1, intent="answer_right", child_text="food",
            elapsed_ms=1200, session_after={"tutor_reply": "Yes.", "block_id": "blk_1", "substep": "main"},
        ))
        db.commit()
        compared = compare_runs(db, UUID(str(goals_id)), UUID(str(block_id)))
        assert compared["goals"]["cost_per_lesson_usd"] == 0.12
        assert compared["blocks"]["cost_per_lesson_usd"] == 0.08
        assert compared["goals"]["median_turn_ms"] == 1800
        assert compared["blocks"]["median_turn_ms"] == 1200
        assert compared["cost_ratio"] == 0.12 / 0.08
        assert compared["speed_delta_ms"] == 600
        assert compared["goals"]["lesson_shape"]["finish_depth"]
    finally:
        if goals_id is not None:
            delete_run(db, UUID(str(goals_id)))
        if block_id is not None:
            delete_run(db, UUID(str(block_id)))
        db.commit()
        db.close()
        _wipe_zz()
