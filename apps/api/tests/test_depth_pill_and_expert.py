"""Depth-button sentences are requests, and a stated GDP limit can earn Expert."""

from app.item_cues import is_hint_request, is_side_question
from app.item_loop import new_item_state
from app.item_score import (
    answer_layer,
    apply_claims,
    is_depth_request,
    is_non_answer,
    raise_depth,
    recompute,
    shows_expert,
    shows_understanding,
    typed_shown_depth,
)

GDP_G1 = {
    "id": "g1",
    "text": "Explain what GDP measures.",
    "child_text": "Explain what GDP measures.",
    "priority": "core",
    "success": {
        "line": "A correct explanation identifies GDP as the market value of final goods and services produced within a country during a period.",
        "checks": [
            "The answer says GDP measures market value.",
            "The answer refers to final goods and services produced within a country's borders.",
            "The answer identifies a period of time.",
        ],
    },
    "basic": "GDP adds up the value of final goods and services produced in a country.",
    "deeper": "GDP counts production within the country's borders during a set period, using market values.",
    "expert": "GDP measures current domestic production, not total wealth, well-being, or all activity people value.",
}

GDP_G2 = {
    "id": "g2",
    "text": "Classify transactions as included in or excluded from GDP.",
    "child_text": "Classify transactions as included in or excluded from GDP.",
    "priority": "core",
    "success": {
        "line": "A correct classification counts new final domestic production and excludes transfers, intermediate goods counted separately, and transactions that are not current production.",
        "checks": [
            "The answer counts newly produced final goods and services made within the country.",
            "The answer excludes transfer payments because they are not payment for current production.",
            "The answer excludes intermediate goods when their value is already included in a final good.",
        ],
    },
    "basic": "Count new final products made in the country; leave out transfers and inputs counted in another product.",
    "deeper": "Check whether a transaction represents current domestic production and whether its value is already counted.",
    "expert": "Distinguish production from ownership transfers and separate intermediate inputs from final output to avoid double counting.",
}

SPEC = {"finish_depth": "deeper", "outcomes": [GDP_G1, GDP_G2], "items": [GDP_G1, GDP_G2]}

BASIC_PILL = "Walk me through the big picture of Explain what GDP measures."
DEEPER_PILL = "Help me understand why and how to use Explain what GDP measures."
EXPERT_PILL = "Challenge me on limits and edge cases for Explain what GDP measures."
WELLBEING = (
    "GDP can say that output is increasing, including pollution clean-up. "
    "It can't say if people are better off as a net result"
)
HOME = "GDP will count the new home, including the materials. It will not count the unpaid childcare"
HINT = "Can you give me a hint? I'm not sure how to use the map labels."
SIDE = "That spacecraft analogy made me wonder: how do satellites stay in orbit without constantly burning fuel?"


def _claim(goal_id: str, quote: str, depth: str, checks: list[bool] | None = None) -> dict:
    return {
        "item_id": goal_id,
        "checks_met": checks if checks is not None else [True, True, True],
        "own_words_met": True,
        "quote": quote,
        "misconception_id": "",
        "level": {"basic": 1, "deeper": 2, "expert": 3}[depth],
        "depth": depth,
    }


def _apply(state: dict, child: str, seen: dict, tutor: str, seq: int = 2) -> dict:
    return apply_claims(
        state,
        SPEC,
        {
            "scored": [{"seq": seq, "goals": [seen], "help_requested": False, "question_asked": False}],
            "revealed": [],
        },
        messages=[
            {"seq": seq - 1, "role": "assistant", "content": tutor},
            {"seq": seq, "role": "user", "content": child},
        ],
        expression_style="analytical",
        source="tutor",
    )


def test_depth_button_sentences_are_non_answers() -> None:
    for line in (BASIC_PILL, DEEPER_PILL, EXPERT_PILL):
        assert is_depth_request(line)
        assert is_non_answer(line)
        assert answer_layer(line, GDP_G1) == ""
        assert answer_layer(line, GDP_G2) == ""
    assert shows_understanding(DEEPER_PILL) is False
    assert shows_expert(EXPERT_PILL) is False
    assert is_hint_request(HINT)
    assert is_side_question(SIDE)
    assert is_non_answer(HINT)
    assert is_non_answer(SIDE)


def test_gdp_deeper_pill_does_not_raise_depth_or_finish_the_goal() -> None:
    state = new_item_state(SPEC)
    raise_depth(state["goals"]["g1"], "basic", True)
    state["goals"]["g1"]["help_latch"] = True
    recompute(state)
    result = _apply(
        state,
        DEEPER_PILL,
        _claim("g1", "Help me understand", "basic"),
        "You've got the Basic big picture. If a company based here makes a product in another country, would that production count?",
    )
    assert result["recorded"] == []
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 1
    assert state["goals"]["g1"]["status"] != "shown_with_help"
    assert state["goals"]["g1"]["status"] != "shown"
    assert str((state["goals"]["g1"].get("evidence") or {}).get("own_words") or "none") == "none"


def test_gdp_expert_pill_is_not_scored_as_an_answer() -> None:
    state = new_item_state(SPEC)
    raise_depth(state["goals"]["g1"], "deeper", False)
    recompute(state)
    result = _apply(
        state,
        EXPERT_PILL,
        _claim("g1", "Challenge me", "expert"),
        "GDP can rise even when well-being does not. How would you challenge that claim?",
    )
    counted = [row for row in result["recorded"] if row.get("result") == "counted"]
    assert counted == []
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 2
    assert str((state["goals"]["g1"].get("evidence") or {}).get("own_words") or "none") == "none"
    assert answer_layer(EXPERT_PILL, GDP_G1) == ""


def test_wellbeing_answer_from_session_5044119a_earns_expert() -> None:
    assert shows_expert(WELLBEING)
    assert answer_layer(WELLBEING, GDP_G1) == "expert"
    assert typed_shown_depth(WELLBEING, "expert", GDP_G1) == "expert"
    state = new_item_state(SPEC)
    raise_depth(state["goals"]["g1"], "deeper", False)
    state["goals"]["g1"]["evidence"]["own_words"] = "independent"
    recompute(state)
    result = _apply(
        state,
        WELLBEING,
        _claim("g1", "can't say", "expert"),
        "In the factory example, if output and pollution both rise, what can GDP tell us, and what can't it tell us about well-being?",
    )
    assert result["recorded"][0]["result"] == "counted"
    assert result["recorded"][0]["depth"] == "expert"
    assert result["recorded"][0]["asked_depth"] == "expert"
    assert result["recorded"][0]["capped"] is False
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 3
    assert state["goals"]["g1"]["status"] == "shown"
    assert state["finish_depth"] == "deeper"


def test_expert_limit_stays_on_the_goal_the_tutor_asked_about() -> None:
    state = new_item_state(SPEC)
    raise_depth(state["goals"]["g1"], "deeper", False)
    state["last_item_ids"] = ["g1"]
    recompute(state)
    result = _apply(
        state,
        HOME,
        _claim("g2", "unpaid childcare", "expert", [False, False, False]),
        "A family buys a newly built home, and a parent provides unpaid childcare—what might GDP count, and what valuable activity might it miss?",
    )
    counted = [row for row in result["recorded"] if row.get("result") == "counted"]
    assert counted
    assert counted[0]["item_id"] == "g1"
    assert counted[0]["depth"] == "expert"
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 3
    assert int(state["goals"]["g2"]["depth_shown"] or 0) == 0


def test_a_later_student_answer_can_raise_deeper_after_the_pill() -> None:
    state = new_item_state(SPEC)
    raise_depth(state["goals"]["g1"], "basic", False)
    recompute(state)
    _apply(
        state,
        DEEPER_PILL,
        _claim("g1", "Help me understand", "deeper"),
        "You've got the Basic big picture.",
        seq=2,
    )
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 1
    answer = (
        "GDP counts production within the country's borders during a set period, "
        "because market values let us add different goods and services."
    )
    result = _apply(
        state,
        answer,
        _claim("g1", "within the country's borders", "deeper"),
        "If that foreign-owned factory makes goods here this year, what two details tell you whether its output belongs in this country's GDP?",
        seq=4,
    )
    assert result["recorded"][0]["result"] == "counted"
    assert result["recorded"][0]["depth"] == "deeper"
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 2
    assert state["goals"]["g1"]["status"] == "shown"
