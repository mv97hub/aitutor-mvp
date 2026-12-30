"""Course-creator model checks that still live in kc_model."""

import pytest

from app.kc_model import (
    DEFAULT_KC_CHAT_MODEL,
    KC_CHAT_MODELS,
    checked_model,
    clean_pairs,
    split_brief,
)


def test_a_three_line_description_splits_once_and_a_summary_stays() -> None:
    split = split_brief("Outline: The river is blue.\nTopics: color; banks\nGoals: Recall the color; Name a bank")
    assert split == {
        "description": "The river is blue.",
        "outline": "The river is blue.",
        "topics": [
            {"topic": "color", "goal": "Recall the color"},
            {"topic": "banks", "goal": "Name a bank"},
        ],
    }
    assert split_brief("The river is blue.") is None
    uneven = split_brief("Outline: Setup.\nTopics: color; banks\nGoals: Recall the color")
    assert uneven is not None
    assert uneven["topics"] == [{"topic": "color", "goal": "Recall the color"}]
    four = split_brief(
        "Outline: The river.\n"
        "Topics: color; banks; current; source\n"
        "Goals: Recall the color; Name a bank; Say the flow; Name the source"
    )
    assert four is not None
    assert four["topics"] == [
        {"topic": "color", "goal": "Recall the color"},
        {"topic": "banks", "goal": "Name a bank"},
        {"topic": "current", "goal": "Say the flow"},
        {"topic": "source", "goal": "Name the source"},
    ]
    assert clean_pairs(four["topics"]) == four["topics"]
    assert clean_pairs([{"topic": "color"}, {"goal": "Name a bank"}, "nope"]) == []


def test_menu_keeps_the_original_models_and_names_a_stronger_default() -> None:
    assert KC_CHAT_MODELS[:3] == ("gpt-4o-mini", "gpt-4o", "gpt-4.1-mini")
    assert DEFAULT_KC_CHAT_MODEL == "gpt-6-luna"
    assert "gpt-6.1-sol" in KC_CHAT_MODELS
    assert "gpt-6-luna" in KC_CHAT_MODELS
    assert KC_CHAT_MODELS[-1] == "~deepseek/deepseek-flash-latest"
    assert checked_model("~deepseek/deepseek-flash-latest") == "~deepseek/deepseek-flash-latest"
    assert checked_model("gpt-4o-mini") == "gpt-4o-mini"
    assert checked_model("gpt-4o") == "gpt-4o"
    assert checked_model("gpt-4.1-mini") == "gpt-4.1-mini"
    assert checked_model("gpt-4.1") == "gpt-4.1"
    assert checked_model("gpt-6.1-sol") == "gpt-6.1-sol"
    assert checked_model("gpt-6-luna") == "gpt-6-luna"
    assert checked_model("") == "gpt-6-luna"
    with pytest.raises(ValueError, match="not allowed"):
        checked_model("deepseek/deepseek-flash-latest")
    with pytest.raises(ValueError, match="not allowed"):
        checked_model("gpt-3.5-turbo")
