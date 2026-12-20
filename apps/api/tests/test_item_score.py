"""Pure goal scoring for a learning-goals lesson."""

import ast
from pathlib import Path

from app.item_score import apply_claims, goal_status, mark_check, recompute, verdict
from app.item_loop import claims_from_tutor, new_item_state
from tests.test_item_creator import FIXTURE
import json


def _spec() -> dict:
    return json.loads(FIXTURE.read_text())


def test_item_score_imports_stay_inside_the_allowed_modules() -> None:
    source = Path(__file__).resolve().parents[1] / "app" / "item_score.py"
    tree = ast.parse(source.read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert "app.kc" not in imported
    assert "app.kc_prompt" not in imported
    assert "app.kc_loop" not in imported
    assert "app.block_score" not in imported
    for path in (
        "app/speech_policy.py",
        "app/graph2/signals.py",
        "app/habit_engine.py",
        "app/blind_evaluator.py",
    ):
        text = (Path(__file__).resolve().parents[1] / path).read_text()
        assert "item_score" not in text
        assert "item_loop" not in text
        assert "item_prompt" not in text


def test_done_rule_levels() -> None:
    state = new_item_state(_spec())
    state["goals"]["g1"]["evidence"]["check"] = "independent"
    assert goal_status(state["goals"]["g1"])[0] == "shown"
    state["goals"]["g2"]["evidence"]["check"] = "independent"
    assert goal_status(state["goals"]["g2"])[0] != "shown"
    state["goals"]["g2"]["evidence"]["own_words"] = "independent"
    assert goal_status(state["goals"]["g2"])[0] == "shown"
    state["goals"]["g3"]["evidence"]["check"] = "independent"
    assert goal_status(state["goals"]["g3"])[0] != "shown"
    state["goals"]["g3"]["evidence"]["new_case"] = "independent"
    assert goal_status(state["goals"]["g3"])[0] == "shown"
    recompute(state)
    assert verdict(state) == "known"


def test_wrong_answer_does_not_lower_a_shown_goal_and_sureness_does_not_change_evidence() -> None:
    state = new_item_state(_spec())
    state["checks"]["chk_1"] = {
        "item_ids": ["g1"],
        "purpose": "recall",
        "options": ["a", "b", "c"],
        "key_index": 1,
        "answered_seq": None,
    }
    state["open_check_id"] = "chk_1"
    state["goals"]["g1"]["evidence"]["check"] = "independent"
    recompute(state)
    mark_check(state, "chk_1", 0, "certain", 4)
    recompute(state)
    assert state["goals"]["g1"]["status"] == "shown"
    assert state["goals"]["g1"]["evidence"]["check"] == "independent"
    assert state["goals"]["g1"]["child_view"] == "certain"


def test_each_claim_test_rejects_with_its_reason() -> None:
    spec = _spec()
    messages = [
        {"seq": 1, "role": "assistant", "content": "The bell is the conditioned stimulus after training."},
        {"seq": 2, "role": "user", "content": "The bell is paired with food until the dog salivates to the bell alone."},
    ]
    base = {
        "item_id": "g2",
        "checks_met": [True, True],
        "own_words_met": True,
        "quote": "paired with food",
        "misconception_id": "",
        "level": 2,
    }

    def run(seen: dict, child: str, seq: int = 2, scored: int = 0) -> str:
        state = new_item_state(spec)
        state["scored_through_seq"] = scored
        rows = apply_claims(
            state,
            spec,
            {"scored": [{"seq": seq, "goals": [seen], "help_requested": False, "question_asked": False}], "revealed": []},
            messages=[{"seq": 1, "role": "assistant", "content": messages[0]["content"]}, {"seq": seq, "role": "user", "content": child}],
            expression_style="short_phrases",
            source="tutor",
        )["rows"]
        return rows[0]["reason"]

    assert run({**base, "checks_met": [True, False]}, messages[1]["content"]) == "checks_not_met"
    assert run({**base, "quote": "not in the message"}, messages[1]["content"]) == "quote_not_found"
    assert run({**base, "quote": "too short"}, "too short") == "too_short"
    assert run({**base, "quote": "conditioned stimulus"}, "The bell is the conditioned stimulus after training.") == "copied_tutor"
    state = new_item_state(spec)
    state["checks"]["chk_1"] = {"item_ids": ["g2"], "answered_seq": 2, "purpose": "recall"}
    rows = apply_claims(
        state,
        spec,
        {"scored": [{"seq": 2, "goals": [base], "help_requested": False, "question_asked": False}], "revealed": []},
        messages=messages,
        expression_style="short_phrases",
        source="tutor",
    )["rows"]
    assert rows[0]["reason"] == "was_a_check"
    assert run({**base, "item_id": "g9"}, messages[1]["content"]) == "unknown_goal"
    assert run(base, messages[1]["content"], seq=2, scored=2) == "not_this_message"


def test_false_own_words_writes_no_evidence_and_counts_a_reject() -> None:
    spec = _spec()
    state = new_item_state(spec)
    child = "The bell is paired with food until the dog salivates to the bell alone."
    result = apply_claims(
        state,
        spec,
        {
            "scored": [
                {
                    "seq": 2,
                    "goals": [{"item_id": "g2", "checks_met": [False, False], "own_words_met": False, "quote": "", "misconception_id": "", "level": 1}],
                    "help_requested": False,
                    "question_asked": False,
                }
            ],
            "revealed": [],
        },
        messages=[{"seq": 2, "role": "user", "content": child}],
        expression_style="short_phrases",
        source="tutor",
    )
    assert result["rows"] == []
    assert state["goals"]["g2"]["own_words_rejects"] == 1


def test_claims_from_a_misshaped_decision_are_empty() -> None:
    claims = claims_from_tutor("nope", 2, 3)
    assert claims["scored"][0]["goals"] == []
    assert claims["revealed"] == []


def test_scorer_source_and_a_reveal_between_two_messages() -> None:
    spec = _spec()
    state = new_item_state(spec)
    child = "The bell is paired with food until the dog salivates to the bell alone."
    seen = {
        "item_id": "g2",
        "checks_met": [True, True],
        "own_words_met": True,
        "quote": "paired with food",
        "misconception_id": "",
        "level": 2,
    }
    result = apply_claims(
        state,
        spec,
        {
            "scored": [
                {"seq": 2, "goals": [seen], "help_requested": False, "question_asked": False},
                {"seq": 4, "goals": [seen], "help_requested": False, "question_asked": False},
            ],
            "revealed": [{"seq": 3, "item_ids": ["g2"]}],
        },
        messages=[
            {"seq": 2, "role": "user", "content": child},
            {"seq": 3, "role": "assistant", "content": "Here is the idea."},
            {"seq": 4, "role": "user", "content": child},
        ],
        expression_style="short_phrases",
        source="scorer",
    )
    assert [row["decided_by"] for row in result["rows"]] == ["scorer", "scorer"]
    assert result["rows"][0]["with_help"] is False
    assert result["rows"][1]["with_help"] is True
