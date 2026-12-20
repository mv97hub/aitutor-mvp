"""Learning-goal spec validation. No database and no model call."""

from copy import deepcopy
from pathlib import Path

from app.item_spec import (
    DEFAULT_STEERING_MODE,
    STEERING_MODES,
    clean_spec,
    course_problems,
    derive_claims,
    spec_problems,
    steering_mode_of,
)

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "items_classical_conditioning.json"
OUTCOMES = [
    {"id": "o1", "text": "Explain how classical conditioning produces a learned response."},
    {"id": "o2", "text": "Tell classical conditioning apart from operant conditioning in a new example."},
    {"id": "o3", "text": "Predict how a conditioned response weakens and returns."},
]
RULE = {
    "version": 1,
    "core_min": 3,
    "core_max": 5,
    "stretch_max": 2,
    "default_target_level": 2,
    "wonder_turns": 2,
    "turn_box": 30,
}


def _spec() -> dict:
    import json

    return json.loads(FIXTURE.read_text())


def test_the_fixture_has_no_problems_against_the_example_outcomes() -> None:
    assert spec_problems(_spec(), OUTCOMES, RULE) == []
    assert DEFAULT_STEERING_MODE == "tutor_proposes"
    assert STEERING_MODES == ("free_chat_scored", "tutor_proposes")
    assert steering_mode_of("") == "tutor_proposes"
    assert steering_mode_of(None) == "tutor_proposes"


def test_two_core_goals_are_a_problem() -> None:
    spec = _spec()
    spec["items"] = spec["items"][:2]
    spec["items"][0]["outcome_ids"] = ["o1", "o2", "o3"]
    problems = spec_problems(spec, OUTCOMES, RULE)
    assert any("3 to 5 must-have goals" in item for item in problems)


def test_six_core_goals_are_a_problem() -> None:
    spec = _spec()
    extra = deepcopy(spec["items"][0])
    extra["id"] = "g4"
    extra2 = deepcopy(spec["items"][1])
    extra2["id"] = "g5"
    extra3 = deepcopy(spec["items"][2])
    extra3["id"] = "g6"
    spec["items"].extend([extra, extra2, extra3])
    problems = spec_problems(spec, OUTCOMES, RULE)
    assert any("3 to 5 must-have goals" in item for item in problems)


def test_a_statement_starting_understand_is_a_problem() -> None:
    spec = _spec()
    spec["items"][0]["statement"] = "Understand the four parts of classical conditioning in an example."
    problems = spec_problems(spec, OUTCOMES, RULE)
    assert any("observable verb" in item and "understand" in item for item in problems)


def test_a_goal_with_no_success_check_is_a_problem() -> None:
    spec = _spec()
    spec["items"][0]["success"]["checks"] = []
    problems = spec_problems(spec, OUTCOMES, RULE)
    assert any("one to three success checks" in item for item in problems)


def test_an_unknown_outcome_id_is_a_problem() -> None:
    spec = _spec()
    spec["items"][0]["outcome_ids"] = ["o9"]
    problems = spec_problems(spec, OUTCOMES, RULE)
    assert any("o9" in item and "not on this course" in item for item in problems)


def test_an_outcome_no_core_goal_serves_is_a_problem() -> None:
    spec = _spec()
    for item in spec["items"]:
        item["outcome_ids"] = ["o1"]
    spec["items"][1]["outcome_ids"] = ["o1", "o2"]

    class Goal:
        outcomes = OUTCOMES
        done_rule = RULE

    class Node:
        title = "Classical conditioning"
        learning_spec = spec

    problems = course_problems(Goal(), [Node()])
    assert any("o3" in item and "not served by any must-have goal" in item for item in problems)


def test_a_fixed_check_answer_index_out_of_range_is_a_problem() -> None:
    spec = _spec()
    spec["fixed_check"]["answer_index"] = 9
    problems = spec_problems(spec, OUTCOMES, RULE)
    assert any("answer_index is out of range" in item for item in problems)


def test_a_fixed_check_on_a_stretch_goal_is_a_problem() -> None:
    spec = _spec()
    stretch = deepcopy(spec["items"][0])
    stretch["id"] = "g4"
    stretch["priority"] = "stretch"
    stretch["statement"] = "Identify a conditioned stimulus in a classroom example of pairing."
    stretch["child_text"] = "Name the signal in a classroom example."
    spec["items"].append(stretch)
    spec["fixed_check"]["item_id"] = "g4"
    problems = spec_problems(spec, OUTCOMES, RULE)
    assert any("must-have goal" in item for item in problems)


def test_derive_claims_returns_one_claim_per_core_goal() -> None:
    spec = _spec()
    stretch = deepcopy(spec["items"][0])
    stretch["id"] = "g4"
    stretch["priority"] = "stretch"
    spec["items"].append(stretch)
    claims = derive_claims(spec)
    assert [item["id"] for item in claims] == ["g1", "g2", "g3"]
    assert claims[0]["statement"] == spec["items"][0]["statement"]
    assert claims[0]["skills"] == ["evidence"]


def test_clean_spec_trims_and_drops_unknown_keys() -> None:
    cleaned = clean_spec({"version": 1, "big_question": "  How can a sound make a dog's mouth water?  ", "extra": 1})
    assert "extra" not in cleaned
    assert cleaned["big_question"] == "How can a sound make a dog's mouth water?"
    assert cleaned["items"] == []
