"""Harness checks that still apply to goals lessons."""

from sqlalchemy import select

from app.database import SessionLocal
from app.harness import ensure_fixture
from app.kc import load_targets
from app.harness_checks import UNSCORED_INTENTS, automatic_checks, instruction_rows
from app.harness_scenario_fixture import SCENARIO_FIXTURE_CODE, scenario_fixture_document
from app.models import KcGoal


def test_idk_is_not_flagged_as_misread_in_harness_checks() -> None:
    assert "idk" not in UNSCORED_INTENTS
    checks = automatic_checks(
        [
            {
                "intent": "idk",
                "child_text": "idk",
                "tutor_reply": "Let's break it down together. What do rivers carry?",
                "expected": "A town far from a river would have a harder time moving food and people.",
                "loop_result": {"stayed": True, "advanced": False, "closed": "", "attempt_counted": True},
            }
        ],
        ended_how="completed",
        response_length="balanced",
    )
    assert checks["misread"] == []


def test_ask_no_question_respects_conditional_close_branches() -> None:
    conditional_prompt = (
        "If correct: close. Set decision to advance. Close in one sentence. Ask no question.\n"
        "If not: stay. Set decision to stay. Stay on this step."
    )
    stayed_rows = {
        r["id"]: r
        for r in instruction_rows(
            conditional_prompt,
            "Try again: what stays the same in both cases?",
            loop_result={"stayed": True, "advanced": False, "closed": "", "ended_unit": False},
        )
    }
    assert stayed_rows["ask_no_question"]["present"] is False

    closed_rows = {
        r["id"]: r
        for r in instruction_rows(
            conditional_prompt,
            "Nice work! Ready for the next one?",
            loop_result={"stayed": False, "advanced": False, "closed": "passed", "ended_unit": False},
        )
    }
    assert closed_rows["ask_no_question"]["present"] is True
    assert closed_rows["ask_no_question"]["obeyed"] is False

    unconditional_prompt = "Decision: close. Set decision to complete. This reply ends the unit. Close it. Ask no question."
    uncond_rows = {
        r["id"]: r
        for r in instruction_rows(
            unconditional_prompt,
            "Want to keep going?",
            loop_result={"stayed": False, "advanced": False, "closed": "", "ended_unit": False},
        )
    }
    assert uncond_rows["ask_no_question"]["present"] is True
    assert uncond_rows["ask_no_question"]["obeyed"] is False


def test_fixture_document_is_a_ready_goals_course() -> None:
    doc = scenario_fixture_document()
    component = doc["units"][0]["components"][0]
    assert component["learning_spec"]["outcomes"]
    assert component["blocks"] == []

    with SessionLocal() as db:
        first = ensure_fixture(db)
        course = db.scalar(select(KcGoal).where(KcGoal.code == SCENARIO_FIXTURE_CODE))
        assert course is not None
        assert course.ready is True
        node = load_targets(db, course)[0]
        assert isinstance(node.learning_spec, dict) and node.learning_spec.get("outcomes")
        second = ensure_fixture(db)
        assert second["id"] == first["id"]
        db.rollback()
