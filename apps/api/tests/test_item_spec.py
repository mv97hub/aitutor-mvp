"""Learning-goal spec validation. No database and no model call."""

from copy import deepcopy
from pathlib import Path

from app.item_spec import (
    DEFAULT_STEERING_MODE,
    STEERING_MODES,
    clean_spec,
    convert_spec,
    course_problems,
    depth_from_verb,
    derive_claims,
    editor_spec,
    finish_depth_from_audience,
    read_spec,
    spec_problems,
    steering_mode_of,
    store_spec,
)

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "items_classical_conditioning.json"
KEY_ITEMS = [
    "Unconditioned stimulus and response",
    "Conditioned stimulus and response",
    "Pairing a signal with the unconditioned stimulus",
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


def _fixture() -> dict:
    import json

    return json.loads(FIXTURE.read_text())


def _fill_depth_lines(spec: dict) -> dict:
    for item in spec.get("outcomes") or []:
        line = str((item.get("success") or {}).get("line") or "")
        item["basic"] = item.get("basic") or line
        item["deeper"] = item.get("deeper") or "The child can say how the parts of this outcome cause the result."
        item["expert"] = item.get("expert") or "The child can weigh two readings of this outcome a careful reader can defend."
    filled = []
    for item in spec.get("key_items") or []:
        text = item["text"] if isinstance(item, dict) else str(item)
        filled.append(
            {
                "text": text,
                "basic": f"The high-level picture of {text}.",
                "deeper": f"How {text} connects to the rest of the lesson.",
                "expert": f"The limits of {text} and a second reading a careful reader can defend.",
            }
        )
    spec["key_items"] = filled
    return spec


def _ready_spec() -> dict:
    spec = convert_spec(_fixture())
    spec["key_items"] = list(KEY_ITEMS)
    return _fill_depth_lines(spec)


def test_the_classical_conditioning_fixture_converts_to_outcomes() -> None:
    converted = convert_spec(_fixture())
    assert converted["version"] == 2
    assert "items" not in converted
    assert converted["key_items"] == []
    assert [item["id"] for item in converted["outcomes"]] == ["g1", "g2", "g3"]
    assert converted["outcomes"][0]["text"] == "Name the four parts of classical conditioning in an example."
    assert "statement" not in converted["outcomes"][0]
    assert "child_text" not in converted["outcomes"][0]
    assert "outcome_ids" not in converted["outcomes"][0]
    assert converted["outcomes"][0]["success"]["line"]
    assert converted["fixed_check"]["item_id"] == "g1"


def test_a_version_1_lesson_converts_child_text_or_the_statement() -> None:
    lesson = {
        "version": 1,
        "big_question": "How does rain form in the sky?",
        "hooks": ["Why do puddles dry?"],
        "items": [
            {
                "id": "g1",
                "statement": "Name the three states of water in the water cycle.",
                "child_text": "Name the three states of water.",
                "kind": "fact",
                "target_level": 1,
                "priority": "core",
                "success": {"line": "Ice, liquid and vapour are named.", "checks": ["Names all three states."]},
                "skills": ["evidence"],
                "misconceptions": [],
                "outcome_ids": ["o1"],
            },
            {
                "id": "g2",
                "statement": "Explain how a puddle dries on a sunny day.",
                "child_text": "",
                "kind": "cause",
                "target_level": 2,
                "priority": "core",
                "success": {"line": "The puddle evaporates into water vapour.", "checks": ["Says the water evaporates."]},
                "skills": ["causes"],
                "misconceptions": [],
                "outcome_ids": ["o1"],
            },
        ],
        "material": [],
        "fixed_check": {
            "question": "What happens to a puddle on a sunny day?",
            "options": ["It evaporates", "It freezes", "It turns into rock"],
            "answer_index": 0,
            "item_id": "g1",
        },
    }
    converted = convert_spec(lesson)
    assert converted["outcomes"][0]["text"] == "Name the three states of water."
    assert converted["outcomes"][1]["text"] == "Explain how a puddle dries on a sunny day."
    assert converted["key_items"] == []
    runtime = clean_spec(lesson)
    assert runtime["items"][0]["child_text"] == "Name the three states of water."
    assert runtime["outcomes"][1]["text"] == "Explain how a puddle dries on a sunny day."


def test_a_ready_lesson_needs_no_course_outcomes_and_no_fixed_check() -> None:
    spec = _ready_spec()
    spec.pop("fixed_check", None)
    assert spec_problems(spec, [], RULE) == []
    assert spec_problems(spec, None, RULE) == []

    class Goal:
        outcomes = []
        done_rule = RULE

    class Node:
        title = "Classical conditioning"
        learning_spec = spec

    assert course_problems(Goal(), [Node()]) == []
    assert DEFAULT_STEERING_MODE == "tutor_proposes"
    assert STEERING_MODES == ("free_chat_scored", "tutor_proposes")
    assert steering_mode_of("") == "tutor_proposes"
    assert steering_mode_of(None) == "tutor_proposes"


def test_the_converted_fixture_is_ready_once_key_items_are_added() -> None:
    assert spec_problems(_ready_spec(), [], RULE) == []


def test_two_core_outcomes_are_a_problem() -> None:
    spec = _ready_spec()
    spec["outcomes"] = spec["outcomes"][:2]
    problems = spec_problems(spec, [], RULE)
    assert any("3 to 5 must-have outcomes" in item for item in problems)


def test_six_core_outcomes_are_a_problem() -> None:
    spec = _ready_spec()
    extra = deepcopy(spec["outcomes"][0])
    extra["id"] = "g4"
    extra2 = deepcopy(spec["outcomes"][1])
    extra2["id"] = "g5"
    extra3 = deepcopy(spec["outcomes"][2])
    extra3["id"] = "g6"
    spec["outcomes"].extend([extra, extra2, extra3])
    problems = spec_problems(spec, [], RULE)
    assert any("3 to 5 must-have outcomes" in item for item in problems)


def test_a_sentence_starting_understand_is_a_problem() -> None:
    spec = _ready_spec()
    spec["outcomes"][0]["text"] = "Understand the four parts of classical conditioning in an example."
    problems = spec_problems(spec, [], RULE)
    assert any("observable verb" in item and "understand" in item for item in problems)


def test_an_outcome_with_no_success_check_is_a_problem() -> None:
    spec = _ready_spec()
    spec["outcomes"][0]["success"]["checks"] = []
    problems = spec_problems(spec, [], RULE)
    assert any("one to three success checks" in item for item in problems)


def test_missing_key_items_are_a_problem() -> None:
    spec = convert_spec(_fixture())
    problems = spec_problems(spec, [], RULE)
    assert any("three to seven key items" in item for item in problems)


def test_a_must_have_outcome_needs_basic_deeper_and_expert_lines() -> None:
    spec = _ready_spec()
    spec["outcomes"][0]["deeper"] = ""
    spec["outcomes"][0]["expert"] = "short"
    problems = spec_problems(spec, [], RULE)
    assert any("Deeper line" in item for item in problems)
    assert any("Expert line" in item for item in problems)
    stretch = deepcopy(spec["outcomes"][0])
    stretch["id"] = "g4"
    stretch["priority"] = "stretch"
    stretch["text"] = "Name the signal in a classroom example."
    stretch["deeper"] = ""
    stretch["expert"] = ""
    ready = _ready_spec()
    ready["outcomes"].append(stretch)
    assert spec_problems(ready, [], RULE) == []


def test_a_fixed_check_answer_index_out_of_range_is_a_problem() -> None:
    spec = _ready_spec()
    spec["fixed_check"]["answer_index"] = 9
    problems = spec_problems(spec, [], RULE)
    assert any("answer_index is out of range" in item for item in problems)


def test_a_fixed_check_on_a_stretch_outcome_is_a_problem() -> None:
    spec = _ready_spec()
    stretch = deepcopy(spec["outcomes"][0])
    stretch["id"] = "g4"
    stretch["priority"] = "stretch"
    stretch["text"] = "Name the signal in a classroom example."
    spec["outcomes"].append(stretch)
    spec["fixed_check"]["item_id"] = "g4"
    problems = spec_problems(spec, [], RULE)
    assert any("must-have outcome" in item for item in problems)


def test_derive_claims_returns_one_claim_per_core_outcome() -> None:
    spec = _ready_spec()
    stretch = deepcopy(spec["outcomes"][0])
    stretch["id"] = "g4"
    stretch["priority"] = "stretch"
    spec["outcomes"].append(stretch)
    claims = derive_claims(spec)
    assert [item["id"] for item in claims] == ["g1", "g2", "g3"]
    assert claims[0]["statement"] == spec["outcomes"][0]["text"]
    assert claims[0]["skills"] == ["evidence"]


def test_depth_comes_from_the_verb_when_the_draft_omits_it() -> None:
    assert depth_from_verb("Name the four parts of classical conditioning.") == 1
    assert depth_from_verb("Explain how a signal comes to cause a response.") == 2
    assert depth_from_verb("Predict what happens when the signal keeps coming.") == 3
    stored = store_spec(
        {
            "version": 2,
            "big_question": "How can a sound make a dog's mouth water?",
            "outcomes": [
                {
                    "id": "g1",
                    "text": "Name the four parts of classical conditioning in an example.",
                    "depth": "recall",
                    "priority": "core",
                    "success": {"line": "Each part is named.", "checks": ["Names all four parts."]},
                }
            ],
            "key_items": ["Bell", "Food", "Pairing"],
        }
    )
    assert stored["outcomes"][0]["target_level"] == 1
    omitted = store_spec(
        {
            "version": 2,
            "outcomes": [{"id": "g1", "text": "Predict what happens when the pairing stops."}],
        }
    )
    assert omitted["outcomes"][0]["target_level"] == 3
    assert omitted["outcomes"][0]["kind"] == "concept"


def test_clean_spec_trims_and_drops_unknown_keys() -> None:
    cleaned = clean_spec({"version": 1, "big_question": "  How can a sound make a dog's mouth water?  ", "extra": 1})
    stored = store_spec({"version": 1, "big_question": "  How can a sound make a dog's mouth water?  ", "extra": 1})
    assert "extra" not in cleaned
    assert "extra" not in stored
    assert cleaned["big_question"] == "How can a sound make a dog's mouth water?"
    assert cleaned["outcomes"] == []
    assert cleaned["items"] == []
    assert stored["version"] == 2


def _current_lesson() -> dict:
    """Today's version 2 lesson: outcomes with a grading line, string key items."""
    spec = convert_spec(_fixture())
    spec["key_items"] = list(KEY_ITEMS)
    for item in spec["outcomes"]:
        item.pop("basic", None)
        item.pop("deeper", None)
        item.pop("expert", None)
    spec.pop("finish_depth", None)
    return spec


def test_a_current_lesson_converts_depth_lines_and_object_key_items() -> None:
    current = _current_lesson()
    assert current["key_items"] == KEY_ITEMS
    assert "basic" not in current["outcomes"][0]
    converted = convert_spec(current, audience="12-14")
    assert converted["finish_depth"] == "deeper"
    first = converted["outcomes"][0]
    assert first["basic"] == first["success"]["line"]
    assert first["deeper"] == ""
    assert first["expert"] == ""
    assert converted["key_items"] == [
        {"text": KEY_ITEMS[0], "basic": "", "deeper": "", "expert": ""},
        {"text": KEY_ITEMS[1], "basic": "", "deeper": "", "expert": ""},
        {"text": KEY_ITEMS[2], "basic": "", "deeper": "", "expert": ""},
    ]
    runtime = read_spec(current, audience="9-11")
    assert runtime["key_items"] == KEY_ITEMS
    assert runtime["outcomes"][0]["basic"] == runtime["outcomes"][0]["success"]["line"]
    stored_objects = convert_spec(converted, audience="12-14")
    assert read_spec(stored_objects)["key_items"] == KEY_ITEMS
    problems = spec_problems(converted, [], RULE)
    assert any("Deeper line" in item for item in problems)
    assert any("Expert line" in item for item in problems)
    ready = _fill_depth_lines(converted)
    assert spec_problems(ready, [], RULE) == []
    shown = editor_spec(ready, audience="12-14")
    assert shown["key_items"][0]["text"] == KEY_ITEMS[0]
    assert shown["finish_depth"] == "deeper"


def test_finish_depth_starts_from_the_course_audience() -> None:
    assert finish_depth_from_audience("6-8") == "basic"
    assert finish_depth_from_audience("9-11") == "basic"
    assert finish_depth_from_audience("12-14") == "deeper"
    assert finish_depth_from_audience("15-17") == "deeper"
    assert finish_depth_from_audience("university") == "expert"
    lesson = _current_lesson()
    assert convert_spec(lesson, audience="9-11")["finish_depth"] == "basic"
    assert convert_spec(lesson, audience="15-17")["finish_depth"] == "deeper"
    kept = convert_spec({**convert_spec(lesson, audience="9-11"), "finish_depth": "expert"}, audience="9-11")
    assert kept["finish_depth"] == "expert"


def test_old_string_key_items_still_read() -> None:
    lesson = {
        "version": 2,
        "big_question": "How can a sound make a dog's mouth water?",
        "outcomes": [
            {
                "id": "g1",
                "text": "Name the four parts of classical conditioning in an example.",
                "kind": "fact",
                "target_level": 1,
                "priority": "core",
                "success": {"line": "Each part is named in the example.", "checks": ["Names all four parts."]},
            }
        ],
        "key_items": ["Bell", "Food", "Pairing"],
    }
    stored = store_spec(lesson)
    assert [item["text"] for item in stored["key_items"]] == ["Bell", "Food", "Pairing"]
    assert stored["outcomes"][0]["basic"] == "Each part is named in the example."
    assert read_spec(lesson)["key_items"] == ["Bell", "Food", "Pairing"]
    assert read_spec(stored)["key_items"] == ["Bell", "Food", "Pairing"]
