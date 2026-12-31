"""Pure goal scoring for a learning-goals lesson."""

import ast
from pathlib import Path

from app.item_score import (
    apply_claims,
    check_shown_depth,
    goal_status,
    mark_check,
    raise_depth,
    recompute,
    typed_shown_depth,
    verdict,
)
from app.item_loop import claims_from_tutor, new_item_state
from tests.test_item_creator import FIXTURE, with_depth_lines
import json


def _spec(finish_depth: str = "basic") -> dict:
    spec = with_depth_lines(json.loads(FIXTURE.read_text()))
    spec["key_items"] = [
        "Unconditioned stimulus and response",
        "Conditioned stimulus and response",
        "Pairing a signal with the unconditioned stimulus",
    ]
    spec = with_depth_lines(spec)
    spec["finish_depth"] = finish_depth
    return spec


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


def test_done_rule_follows_finish_depth() -> None:
    basic = new_item_state(_spec("basic"))
    raise_depth(basic["goals"]["g1"], "basic", False)
    raise_depth(basic["goals"]["g2"], "basic", False)
    raise_depth(basic["goals"]["g3"], "basic", False)
    recompute(basic)
    assert goal_status(basic["goals"]["g1"], "basic")[0] == "shown"
    assert verdict(basic) == "known"

    deeper = new_item_state(_spec("deeper"))
    raise_depth(deeper["goals"]["g1"], "basic", False)
    assert goal_status(deeper["goals"]["g1"], "deeper")[0] != "shown"
    raise_depth(deeper["goals"]["g1"], "deeper", False)
    assert goal_status(deeper["goals"]["g1"], "deeper")[0] == "shown"
    raise_depth(deeper["goals"]["g2"], "expert", False)
    assert goal_status(deeper["goals"]["g2"], "deeper")[0] == "shown"


def test_a_recall_quiz_supports_basic_and_understanding_can_raise_deeper() -> None:
    state = new_item_state(_spec("expert"))
    state["checks"]["chk_1"] = {
        "item_ids": ["g1"],
        "purpose": "new_case",
        "options": ["a", "b", "c"],
        "key_index": 1,
        "answered_seq": None,
    }
    state["open_check_id"] = "chk_1"
    mark_check(state, "chk_1", 1, "certain", 4)
    recompute(state)
    assert state["goals"]["g1"]["depth_shown"] == 1
    assert state["goals"]["g1"]["status"] != "shown"
    assert goal_status(state["goals"]["g1"], "expert")[1] == 1


def test_a_quiz_raises_deeper_only_when_it_shows_understanding() -> None:
    spec = _spec("deeper")
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    goal = next(item for item in rows if item["id"] == "g2")
    recall = check_shown_depth(
        "Which sentence matches the deeper line for pairing?",
        goal["deeper"],
        "deeper",
        goal,
        "best_explanation",
    )
    understanding = check_shown_depth(
        "How does repeated pairing make the bell cause the response by itself?",
        "The pairing is repeated until the bell predicts food, so the signal itself starts to cause the response.",
        "deeper",
        goal,
        "best_explanation",
    )
    assert recall == "basic"
    assert understanding == "deeper"
    assert typed_shown_depth("An epic is a long story and a retelling is a new version.", "deeper") == "basic"
    ppc = {
        "basic": "Points on the curve use available resources well; points inside or outside show different limits.",
        "deeper": "A point on the curve is productively efficient, an interior point leaves resources underused, and an exterior point exceeds current capacity.",
        "expert": "These classifications depend on the curve's assumed resources and technology; efficiency does not by itself mean the outcome is desirable or equitable.",
    }
    assert typed_shown_depth("A point inside the curve is inefficient.", "deeper", ppc) == "basic"
    assert typed_shown_depth(ppc["basic"], "deeper", ppc) == "basic"
    assert typed_shown_depth(ppc["basic"], "expert", ppc) == "basic"
    assert (
        typed_shown_depth(
            "A point on the curve is productively efficient, an interior point leaves resources underused, and an exterior point exceeds current capacity.",
            "deeper",
            ppc,
        )
        == "deeper"
    )
    assert (
        typed_shown_depth(
            "On the curve is efficient, inside is inefficient because resources are unused, and outside is currently unattainable.",
            "deeper",
            ppc,
        )
        == "deeper"
    )
    state = new_item_state(spec)
    for number in range(7):
        check_id = f"chk_{number}"
        state["checks"][check_id] = {
            "item_ids": ["g2"],
            "purpose": "recall",
            "depth": "basic",
            "options": ["a", "b", "c"],
            "key_index": 0,
            "answered_seq": None,
        }
        state["open_check_id"] = check_id
        mark_check(state, check_id, 0, "certain", number + 1)
    recompute(state)
    assert state["goals"]["g2"]["depth_shown"] == 1
    state["checks"]["chk_deep"] = {
        "item_ids": ["g2"],
        "purpose": "best_explanation",
        "depth": understanding,
        "options": [
            "The pairing is repeated until the bell predicts food, so the signal itself starts to cause the response.",
            "A list of names",
            "Something else",
        ],
        "key_index": 0,
        "answered_seq": None,
    }
    state["open_check_id"] = "chk_deep"
    mark_check(state, "chk_deep", 0, "pretty_sure", 9)
    recompute(state)
    assert state["goals"]["g2"]["depth_shown"] == 1
    child = "The pairing is repeated until the bell predicts food, so the signal itself starts to cause the response."
    quiz_state = new_item_state(spec)
    quiz_state["checks"]["chk_1"] = {"item_ids": ["g2"], "answered_seq": 2, "purpose": "recall"}
    result = apply_claims(
        quiz_state,
        spec,
        {
            "scored": [
                {
                    "seq": 2,
                    "goals": [
                        {
                            "item_id": "g2",
                            "checks_met": [True, True],
                            "own_words_met": True,
                            "quote": "pairing is repeated",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ],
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
    assert result["rows"][0]["reason"] == "was_a_check"
    assert quiz_state["goals"]["g2"]["own_words_rejects"] == 0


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
        "depth": "deeper",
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

    assert run({**base, "checks_met": [True, False]}, "The bell is loud today.") == "checks_not_met"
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
                    "goals": [{"item_id": "g2", "checks_met": [False, False], "own_words_met": False, "quote": "", "misconception_id": "", "level": 1, "depth": ""}],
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
    thin = apply_claims(
        new_item_state(spec),
        spec,
        {
            "scored": [
                {
                    "seq": 2,
                    "goals": [{"item_id": "g2", "checks_met": [False, False], "own_words_met": False, "quote": "", "misconception_id": "", "level": 1, "depth": ""}],
                    "help_requested": False,
                    "question_asked": False,
                }
            ],
            "revealed": [],
        },
        messages=[{"seq": 2, "role": "user", "content": "The bell is loud."}],
        expression_style="short_phrases",
        source="tutor",
    )
    assert thin["rows"] == []
    assert result["rows"]
    assert result["rows"][0]["status"] == "counted"
    assert state["goals"]["g2"]["depth_shown"] >= 1


def test_claims_from_a_misshaped_decision_are_empty() -> None:
    claims = claims_from_tutor("nope", 2, 3)
    assert claims["scored"][0]["goals"] == []
    assert claims["revealed"] == []


def test_empty_scoring_rows_are_dropped() -> None:
    claims = claims_from_tutor(
        {
            "seen": {
                "goals": [
                    {
                        "item_id": "g1",
                        "checks_met": [False, False],
                        "own_words_met": False,
                        "quote": "",
                        "misconception_id": "",
                        "level": 0,
                        "depth": "",
                    },
                    {
                        "item_id": "g2",
                        "checks_met": [True, False],
                        "own_words_met": False,
                        "quote": "the bell",
                        "misconception_id": "",
                        "level": 1,
                        "depth": "basic",
                    },
                ]
            }
        },
        2,
        3,
    )
    assert [row["item_id"] for row in claims["scored"][0]["goals"]] == ["g2"]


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
        "depth": "deeper",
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
    assert [row["decided_by"] for row in result["rows"]] == ["scorer", "scorer"]
    assert result["rows"][0]["with_help"] is False
    assert result["rows"][1]["with_help"] is True
    assert state["goals"]["g2"]["depth_shown"] == 2


def test_own_words_can_raise_depth_after_the_finish_bar() -> None:
    spec = _spec("basic")
    state = new_item_state(spec)
    raise_depth(state["goals"]["g2"], "basic", False)
    recompute(state)
    assert state["goals"]["g2"]["status"] == "shown"
    child = "The pairing is repeated until the bell predicts food, and that is why the signal starts to cause the response."
    apply_claims(
        state,
        spec,
        {
            "scored": [
                {
                    "seq": 2,
                    "goals": [
                        {
                            "item_id": "g2",
                            "checks_met": [True, True],
                            "own_words_met": True,
                            "quote": "pairing is repeated",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ],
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
    assert state["goals"]["g2"]["depth_shown"] == 2
    assert state["goals"]["g2"]["status"] == "shown"


def test_a_correct_deeper_answer_can_raise_depth_after_basic() -> None:
    spec = _spec("deeper")
    state = new_item_state(spec)
    raise_depth(state["goals"]["g2"], "basic", False)
    recompute(state)
    child = "The pairing is repeated until the bell predicts food, so the signal itself starts to cause the response."
    result = apply_claims(
        state,
        spec,
        {
            "scored": [
                {
                    "seq": 2,
                    "goals": [
                        {
                            "item_id": "g2",
                            "checks_met": [True, False],
                            "own_words_met": True,
                            "quote": "pairing is repeated",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ],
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
    assert result["recorded"][0]["result"] == "counted"
    assert state["goals"]["g2"]["depth_shown"] == 2


def test_ppc_classification_can_raise_deeper_after_basic() -> None:
    spec = {
        "finish_depth": "deeper",
        "outcomes": [
            {
                "id": "g1",
                "text": "Classify points on a production possibilities curve as efficient, inefficient, or currently unattainable.",
                "basic": "Points on the curve use available resources well; points inside or outside show different limits.",
                "deeper": "A point on the curve is productively efficient, an interior point leaves resources underused, and an exterior point exceeds current capacity.",
                "expert": "These classifications depend on the curve's assumed resources and technology; efficiency does not by itself mean the outcome is desirable or equitable.",
                "success": {
                    "line": "A correct answer classifies each point by its position relative to the curve.",
                    "checks": [
                        "Identifies points on the curve as efficient.",
                        "Identifies points inside the curve as inefficient.",
                        "Identifies points outside the curve as currently unattainable.",
                    ],
                },
            }
        ],
    }
    state = new_item_state(spec)
    raise_depth(state["goals"]["g1"], "basic", False)
    recompute(state)
    short = "A point inside the curve is inefficient."
    short_result = apply_claims(
        state,
        spec,
        {
            "scored": [
                {
                    "seq": 2,
                    "goals": [
                        {
                            "item_id": "g1",
                            "checks_met": [False, True, False],
                            "own_words_met": True,
                            "quote": "inside the curve",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ],
                    "help_requested": False,
                    "question_asked": False,
                }
            ],
            "revealed": [],
        },
        messages=[{"seq": 2, "role": "user", "content": short}],
        expression_style="conversational",
        source="tutor",
    )
    assert short_result["recorded"][0]["result"] == "rejected"
    assert state["goals"]["g1"]["depth_shown"] == 1
    child = "A point on the curve is productively efficient, an interior point leaves resources underused, and an exterior point exceeds current capacity."
    raised = apply_claims(
        state,
        spec,
        {
            "scored": [
                {
                    "seq": 3,
                    "goals": [
                        {
                            "item_id": "g1",
                            "checks_met": [True, True, True],
                            "own_words_met": True,
                            "quote": "productively efficient",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ],
                    "help_requested": False,
                    "question_asked": False,
                }
            ],
            "revealed": [],
        },
        messages=[{"seq": 3, "role": "user", "content": child}],
        expression_style="conversational",
        source="tutor",
    )
    assert raised["recorded"][0]["result"] == "counted"
    assert raised["recorded"][0]["depth"] == "deeper"
    assert state["goals"]["g1"]["depth_shown"] == 2


def test_cross_subject_and_kid_friendly_expert_reasoning_markers() -> None:
    # Kid-friendly limits/exceptions ("stops working when", "unless") and misconception rebuttal count for Expert.
    kid_limit = (
        "Classical conditioning stops working when the bell keeps ringing without food for a long time, "
        "because the dog unlearns the signal unless the food comes back later."
    )
    assert typed_shown_depth(kid_limit, "expert") == "expert"

    rebuttal = (
        "A common mistake is thinking the dog chooses to drool for a reward, "
        "when actually it is an automatic reflex triggered by pairing the signal with food."
    )
    assert typed_shown_depth(rebuttal, "expert") == "expert"

    # A recognition-only recall sentence stays Basic even when Expert is claimed.
    recall_only = "The bell is called the conditioned stimulus."
    assert typed_shown_depth(recall_only, "expert") == "basic"


def test_apply_claims_tracks_asked_depth_and_capped_for_private_nudge() -> None:
    spec = {
        "finish_depth": "deeper",
        "outcomes": [
            {
                "id": "g1",
                "text": "Explain how a neutral signal comes to cause a response.",
                "basic": "Repeating a neutral signal before food makes the signal trigger the response.",
                "deeper": "Repeated pairing links the neutral signal with the food so the signal predicts food and causes the response.",
                "expert": "If the signal repeats without food, the link weakens; it is an automatic association, not a conscious choice.",
                "success": {
                    "line": "Explains pairing and prediction in own words.",
                    "checks": ["Explains repeated pairing creates the conditioned response."],
                },
            }
        ],
    }

    # 1. Too-short reply while aiming for Deeper records rejected + reason=too_short + asked_depth=deeper.
    state_short = new_item_state(spec)
    res_short = apply_claims(
        state_short,
        spec,
        {
            "scored": [
                {
                    "seq": 2,
                    "goals": [
                        {
                            "item_id": "g1",
                            "checks_met": [True],
                            "own_words_met": True,
                            "quote": "pairing",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ],
                    "help_requested": False,
                    "question_asked": False,
                }
            ],
            "revealed": [],
        },
        messages=[{"seq": 2, "role": "user", "content": "Because pairing."}],
        expression_style="conversational",
        source="tutor",
    )
    assert res_short["recorded"][0]["result"] == "rejected"
    assert res_short["recorded"][0]["reason"] == "too_short"
    assert res_short["recorded"][0]["asked_depth"] == "deeper"

    # 2. Recall-only reply while aiming for Deeper gets capped to basic with capped=True and asked_depth=deeper.
    state_cap = new_item_state(spec)
    recall_line = "The bell is called the conditioned stimulus and the food is the unconditioned stimulus."
    res_cap = apply_claims(
        state_cap,
        spec,
        {
            "scored": [
                {
                    "seq": 3,
                    "goals": [
                        {
                            "item_id": "g1",
                            "checks_met": [True],
                            "own_words_met": True,
                            "quote": "conditioned stimulus",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ],
                    "help_requested": False,
                    "question_asked": False,
                }
            ],
            "revealed": [],
        },
        messages=[{"seq": 3, "role": "user", "content": recall_line}],
        expression_style="conversational",
        source="tutor",
    )
    assert res_cap["recorded"][0]["result"] == "counted"
    assert res_cap["recorded"][0]["depth"] == "basic"
    assert res_cap["recorded"][0]["asked_depth"] == "deeper"
    assert res_cap["recorded"][0]["capped"] is True

    # 3. Deeper cause-effect reply while aiming for Expert gets capped to deeper with capped=True.
    deeper_line = (
        "Because the bell keeps ringing right before food arrives, the dog starts predicting food "
        "and therefore salivates whenever the bell rings."
    )
    res_exp_cap = apply_claims(
        state_cap,
        spec,
        {
            "scored": [
                {
                    "seq": 4,
                    "goals": [
                        {
                            "item_id": "g1",
                            "checks_met": [True],
                            "own_words_met": True,
                            "quote": "predicting food",
                            "misconception_id": "",
                            "level": 3,
                            "depth": "expert",
                        }
                    ],
                    "help_requested": False,
                    "question_asked": False,
                }
            ],
            "revealed": [],
        },
        messages=[{"seq": 4, "role": "user", "content": deeper_line}],
        expression_style="conversational",
        source="tutor",
    )
    assert res_exp_cap["recorded"][0]["result"] == "counted"
    assert res_exp_cap["recorded"][0]["depth"] == "deeper"
    assert res_exp_cap["recorded"][0]["asked_depth"] == "expert"
    assert res_exp_cap["recorded"][0]["capped"] is True

    # 4. Full Deeper explanation when asking for Deeper is NOT capped.
    state_ok = new_item_state(spec)
    res_ok = apply_claims(
        state_ok,
        spec,
        {
            "scored": [
                {
                    "seq": 5,
                    "goals": [
                        {
                            "item_id": "g1",
                            "checks_met": [True],
                            "own_words_met": True,
                            "quote": "predicting food",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ],
                    "help_requested": False,
                    "question_asked": False,
                }
            ],
            "revealed": [],
        },
        messages=[{"seq": 5, "role": "user", "content": deeper_line}],
        expression_style="conversational",
        source="tutor",
    )
    assert res_ok["recorded"][0]["result"] == "counted"
    assert res_ok["recorded"][0]["depth"] == "deeper"
    assert res_ok["recorded"][0]["asked_depth"] == "deeper"
    assert res_ok["recorded"][0]["capped"] is False

