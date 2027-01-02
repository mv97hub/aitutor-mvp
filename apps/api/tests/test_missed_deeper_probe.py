"""Deeper and Expert probes score the student's answer on the goal just asked."""

from app.item_loop import new_item_state
from app.item_score import (
    answer_layer,
    apply_claims,
    is_non_answer,
    raise_depth,
    recompute,
    shows_understanding,
)

MONEY_G1 = {
    "id": "g1",
    "text": "Explain the three functions of money and how they help identify money.",
    "child_text": "Explain the three functions of money and how they help identify money.",
    "priority": "core",
    "success": {
        "line": "A correct answer names money's three functions and explains how they describe what money does.",
        "checks": [
            "Identifies medium of exchange as a function of money.",
            "Identifies unit of account as a function of money.",
            "Identifies store of value as a function of money.",
        ],
    },
    "basic": "Money helps people buy things, compare prices, and save value.",
    "deeper": "Money serves as a medium of exchange, a unit of account, and a store of value.",
    "expert": "An item can perform some of these functions without being counted as money in a given monetary measure.",
}

MONEY_G2 = {
    "id": "g2",
    "text": "Classify cash, checking deposits, bonds, and shares as money or non-money financial assets.",
    "child_text": "Classify cash, checking deposits, bonds, and shares as money or non-money financial assets.",
    "priority": "core",
    "success": {
        "line": "A correct classification treats cash and checking deposits as money in the simplified measure, but bonds and shares as non-money financial assets.",
        "checks": [
            "Classifies cash and checking deposits as money in the simplified measure.",
            "Classifies bonds and shares as financial assets, not money.",
            "Explains that being valuable or sellable does not by itself make an asset money.",
        ],
    },
    "basic": "Cash and checking deposits are money; bonds and shares are not.",
    "deeper": "Money can be used directly for payments, while bonds and shares must usually be sold first.",
    "expert": "Whether an asset counts as money depends on the monetary measure being used, not just its value or liquidity.",
}

MONEY_G3 = {
    "id": "g3",
    "text": "Read a simplified bank balance sheet by identifying its assets and deposit liabilities.",
    "child_text": "Read a simplified bank balance sheet by identifying its assets and deposit liabilities.",
    "priority": "core",
    "success": {
        "line": "A correct reading identifies reserves and loans as bank assets, deposits as bank liabilities, and the balance-sheet relationship.",
        "checks": [
            "Identifies a bank's reserves and loans as assets it owns or is owed.",
            "Identifies customer deposits as liabilities the bank owes to depositors.",
            "States that assets equal liabilities plus equity on a balance sheet.",
        ],
    },
    "basic": "A bank balance sheet shows what the bank owns and what it owes.",
    "deeper": "Reserves and loans are bank assets; customer deposits are bank liabilities.",
    "expert": "The balance sheet balances because assets equal liabilities plus equity, even as individual entries change.",
}

MONEY_G4 = {
    "id": "g4",
    "text": "Explain how a bank loan can increase the money supply when the bank credits a borrower's deposit.",
    "child_text": "Explain how a bank loan can increase the money supply when the bank credits a borrower's deposit.",
    "priority": "core",
    "success": {
        "line": "A correct explanation links the new deposit to an increase in money and records the loan as a bank asset and borrower debt.",
        "checks": [
            "States that the bank records the loan as an asset and a debt for the borrower.",
            "States that the deposit credited to the borrower is a bank liability and counts as money in the simplified measure.",
            "Explains that creating the deposit increases the money supply in that measure.",
        ],
    },
    "basic": "When a bank makes a loan, it can add a deposit the borrower can spend.",
    "deeper": "The bank records a loan asset and a matching deposit liability; the new deposit increases money in the simplified measure.",
    "expert": "Loan-created deposits can expand measured money, but banks cannot lend without limit because lending faces financial and regulatory constraints.",
}

SPEC = {
    "finish_depth": "deeper",
    "outcomes": [MONEY_G1, MONEY_G2, MONEY_G3, MONEY_G4],
    "items": [MONEY_G1, MONEY_G2, MONEY_G3, MONEY_G4],
}

DEEPER_PILL_G1 = "Help me understand why and how to use Explain the three functions of money and how they help identify money."
DEEPER_PILL_G3 = "Help me understand why and how to use Read a simplified bank balance sheet by identifying its assets and deposit liabilities."
BOND_ANSWER = (
    "t doesn't serve letting you pay for goods with it, as you have to sell it first "
    "to get the money to pay for goods"
)
LOAN_ANSWER = "the loan asset is reduced by $50"
BOND_QUESTION = (
    "You've got the Basic picture. At the Deeper level, the three functions are a practical test: "
    "money is useful for paying directly, gives prices a shared unit, and can carry purchasing power "
    "into the future. An asset can do some jobs without doing all three—for instance, a bond may have "
    "a quoted price and hold value, but usually must be sold before you can use its proceeds to pay. "
    "So we classify money by what it does in the payment system, not just by whether it's valuable. "
    "If a bond's price is listed in dollars and it may hold value, but you must sell it before paying "
    "for groceries, which function is the clearest one it does not serve directly?"
)
LOAN_QUESTION = (
    "At the Deeper level, a balance sheet helps you trace who owns what and who owes whom. "
    "Reserves are funds the bank holds, and loans are assets because borrowers owe repayment; "
    "customer deposits are liabilities because the bank owes that money to customers. "
    "For example, if a bank makes a $200 loan and credits the borrower's checking account, "
    "it records a $200 loan asset and a $200 deposit liability—so you can follow both the bank's "
    "claim and its obligation. If the borrower later repays $50 of principal, which balance-sheet "
    "asset decreases?"
)
EXPERT_ANSWER = "A bond can store value and still not be counted as money."
EXPERT_QUESTION = (
    "A bond can hold value and have a price in dollars. When would that still not be enough "
    "for the bond to count as money in the simplified measure?"
)


def _claim(goal_id: str, quote: str, depth: str) -> dict:
    return {
        "item_id": goal_id,
        "checks_met": [True, True, True],
        "own_words_met": True,
        "quote": quote,
        "misconception_id": "",
        "level": {"basic": 1, "deeper": 2, "expert": 3}[depth],
        "depth": depth,
    }


def _apply(state: dict, child: str, seen: dict | None, tutor: str, seq: int = 2) -> dict:
    goals = [seen] if seen is not None else []
    return apply_claims(
        state,
        SPEC,
        {
            "scored": [{"seq": seq, "goals": goals, "help_requested": False, "question_asked": False}],
            "revealed": [],
        },
        messages=[
            {"seq": seq - 1, "role": "assistant", "content": tutor},
            {"seq": seq, "role": "user", "content": child},
        ],
        expression_style="short_phrases",
        source="tutor",
    )


def _ready(depths: dict[str, str], last: list[str]) -> dict:
    state = new_item_state(SPEC)
    for goal_id, depth in depths.items():
        raise_depth(state["goals"][goal_id], depth, False)
        state["goals"][goal_id]["evidence"]["own_words"] = "independent"
    state["last_item_ids"] = last
    recompute(state)
    return state


def test_money_depth_pills_stay_non_answers() -> None:
    for line, goal in ((DEEPER_PILL_G1, MONEY_G1), (DEEPER_PILL_G3, MONEY_G3)):
        assert is_non_answer(line)
        assert answer_layer(line, goal) == ""
    state = _ready({"g1": "basic"}, ["g1"])
    result = _apply(state, DEEPER_PILL_G1, _claim("g1", "Help me understand", "deeper"), BOND_QUESTION)
    assert result["recorded"] == []
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 1


def test_bond_answer_from_session_149b5827_raises_deeper_on_goal_1() -> None:
    assert shows_understanding(BOND_ANSWER) is False
    assert "because" not in BOND_ANSWER
    assert answer_layer(BOND_ANSWER, MONEY_G1, BOND_QUESTION) == "deeper"
    state = _ready({"g1": "basic", "g2": "basic"}, ["g1"])
    result = _apply(state, BOND_ANSWER, _claim("g1", "sell it first", "deeper"), BOND_QUESTION)
    counted = [row for row in result["recorded"] if row.get("result") == "counted"]
    assert counted
    assert counted[0]["item_id"] == "g1"
    assert counted[0]["depth"] == "deeper"
    assert counted[0]["asked_depth"] == "deeper"
    assert counted[0]["capped"] is False
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 2
    assert int(state["goals"]["g2"]["depth_shown"] or 0) == 1
    assert state["finish_depth"] == "deeper"


def test_loan_answer_from_session_149b5827_raises_deeper_on_goal_3() -> None:
    assert shows_understanding(LOAN_ANSWER) is False
    assert answer_layer(LOAN_ANSWER, MONEY_G3, LOAN_QUESTION) == "deeper"
    state = _ready({"g3": "basic", "g4": "basic"}, ["g3"])
    result = _apply(state, LOAN_ANSWER, None, LOAN_QUESTION)
    counted = [row for row in result["recorded"] if row.get("result") == "counted"]
    assert counted
    assert counted[0]["item_id"] == "g3"
    assert counted[0]["depth"] == "deeper"
    assert int(state["goals"]["g3"]["depth_shown"] or 0) == 2
    assert int(state["goals"]["g4"]["depth_shown"] or 0) == 1


def test_short_expert_answer_stays_on_the_probed_goal() -> None:
    assert answer_layer(EXPERT_ANSWER, MONEY_G1, EXPERT_QUESTION) == "expert"
    state = _ready({"g1": "deeper", "g2": "basic"}, ["g1"])
    result = _apply(state, EXPERT_ANSWER, _claim("g2", "counted as money", "expert"), EXPERT_QUESTION)
    counted = [row for row in result["recorded"] if row.get("result") == "counted"]
    assert counted
    assert counted[0]["item_id"] == "g1"
    assert counted[0]["depth"] == "expert"
    assert counted[0]["asked_depth"] == "expert"
    assert counted[0]["capped"] is False
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 3
    assert int(state["goals"]["g2"]["depth_shown"] or 0) == 1
    assert state["finish_depth"] == "deeper"
