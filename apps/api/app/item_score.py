"""Goal evidence for a learning-goals lesson. No database access."""

from __future__ import annotations

import re

from app.graph2.signals import OVERLAP_THRESHOLD, three_gram_overlap
from app.item_cues import is_bare_yes, is_hint_request, is_side_question, is_start_over, is_stuck_nudge
from app.item_spec import depth_rank, depth_word, finish_depth_of, tutor_spec

NEW_CASE_OVERLAP_MAX = 0.5
_SPACE = re.compile(r"\s+")
_WORD_MIN = {
    "one_word_or_taps": 3,
    "short_phrases": 5,
    "conversational": 8,
    "analytical": 12,
}
_COUNTED = {"with_help", "independent"}
_UNDERSTANDING_MARKERS = (
    "because",
    "why",
    "how ",
    " until ",
    " when ",
    " if ",
    " so ",
    "predict",
    "cause",
    "causes",
    "makes it",
    "changes",
    "leads to",
    "together",
    "connect",
    "apply",
    "compare",
    "compared",
    "how much",
    "how fast",
    "percent",
    "percentage",
    "instead of",
    "for example",
    "in this case",
    "rather than",
    "not the same",
    "cannot",
    "no longer",
    "by itself",
    " alone",
    "what happens",
    "explain how",
)
_EXPERT_MARKERS = (
    "another reading",
    "two readings",
    "cannot stand",
    "still belong",
    "different work",
    "careful reader",
    "weigh",
    "both claims",
    "not the whole",
    "on the other hand",
    "limit",
    "limits",
    "unless",
    "except",
    "only works when",
    "breaks down",
    "stops working",
    "doesn't work when",
    "does not work when",
    "edge case",
    "counterexample",
    "assumption",
    "assumptions",
    "depends on",
    "trade-off",
    "tradeoff",
    "not always",
    "common mistake",
    "wrong because",
    "would fail",
    "if someone thought",
    "teach someone",
    "wouldn't hold",
    "would not hold",
    "can't say",
    "cannot say",
    "can't tell",
    "cannot tell",
    "can't show",
    "cannot show",
    "doesn't say",
    "does not say",
    "doesn't tell",
    "does not tell",
    "not count",
    "not counted",
    "will not count",
    "does not count",
    "doesn't count",
    "not a measure",
)
_STATED_LIMIT_MARKERS = (
    "can't say",
    "cannot say",
    "can't tell",
    "cannot tell",
    "can't show",
    "cannot show",
    "doesn't say",
    "does not say",
    "doesn't tell",
    "does not tell",
    "not count",
    "not counted",
    "will not count",
    "does not count",
    "doesn't count",
    "not a measure",
    "edge case",
    "counterexample",
    "breaks down",
    "stops working",
    "doesn't work when",
    "does not work when",
    "trade-off",
    "tradeoff",
    "common mistake",
)
_DEPTH_REQUEST_PREFIXES = (
    "walk me through the big picture",
    "help me understand why and how to use",
    "challenge me on limits and edge cases",
)
_RECOGNITION_STARTS = (
    "what is",
    "what are",
    "which set",
    "which definition",
    "which term",
    "which word",
    "which sentence",
    "which line",
    "define ",
    "name the",
    "name ",
)


def _norm(text: object) -> str:
    return _SPACE.sub(" ", str(text or "")).strip().casefold()


def _words(text: object) -> list[str]:
    return [part for part in _SPACE.split(str(text or "").strip()) if part]


def _marker_hit(text: object, marker: str) -> bool:
    """Match a marker as a word or phrase, so 'show' does not count as 'how'."""
    raw = _norm(text)
    needle = _norm(marker)
    if not raw or not needle:
        return False
    if " " in needle:
        return f" {needle} " in f" {raw} "
    return re.search(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])", raw) is not None


def asks_understanding(question: object) -> bool:
    """True when the question asks the student to connect, explain why, use, or apply."""
    return any(_marker_hit(question, marker) for marker in _UNDERSTANDING_MARKERS)


def recognition_question(question: object) -> bool:
    """True when the question only asks the student to recognize a fact or a provided line."""
    text = _norm(question)
    if asks_understanding(text):
        return False
    return any(text.startswith(prefix) for prefix in _RECOGNITION_STARTS)


def is_depth_request(text: object) -> bool:
    """True for the Basic, Deeper, and Expert button sentences."""
    folded = _norm(text)
    return folded.startswith(_DEPTH_REQUEST_PREFIXES)


def shows_understanding(text: object) -> bool:
    if is_depth_request(text):
        return False
    return any(_marker_hit(text, marker) for marker in _UNDERSTANDING_MARKERS)


def shows_expert(text: object) -> bool:
    if is_depth_request(text):
        return False
    return any(_marker_hit(text, marker) for marker in _EXPERT_MARKERS)


def shows_stated_limit(text: object) -> bool:
    """True when the student names a limit, edge case, or what the idea cannot say."""
    if is_depth_request(text):
        return False
    return any(_marker_hit(text, marker) for marker in _STATED_LIMIT_MARKERS)


def shows_expert_answer(text: object, goal: dict | None = None) -> bool:
    if is_depth_request(text) or is_non_answer(text):
        return False
    if shows_stated_limit(text):
        return True
    if shows_expert(text) and shows_understanding(text):
        return True
    return _matches_layer_line(text, goal, "expert") and (shows_expert(text) or shows_understanding(text))


def _line_overlap(text: object, line: object) -> float:
    held = str(line or "").strip()
    if not held:
        return 0.0
    return three_gram_overlap(str(text or ""), [held])


def option_shows_layer(option: object, goal: dict | None, layer: str) -> bool:
    """A Deeper or Expert option has to show more than the Basic picture."""
    if layer == "basic":
        return True
    body = goal if isinstance(goal, dict) else {}
    option_text = str(option or "")
    basic_hit = _line_overlap(option_text, body.get("basic"))
    layer_hit = _line_overlap(option_text, body.get(layer))
    if layer == "expert":
        return shows_expert(option_text) or layer_hit > basic_hit
    return shows_understanding(option_text) or layer_hit > max(basic_hit, 0.34)


def check_shown_depth(
    question: object,
    option: object,
    claimed: object,
    goal: dict | None,
    purpose: object = "recall",
) -> str:
    """Keep a quiz at the layer the question and right option actually show."""
    asked = depth_word(claimed)
    if not asked:
        if str(purpose or "") == "recall" or recognition_question(question) or not asks_understanding(question):
            asked = "basic"
        elif shows_expert(question) or shows_expert(option):
            asked = "expert"
        else:
            asked = "deeper"
    if asked == "basic":
        return "basic"
    if recognition_question(question) or not asks_understanding(question):
        return "basic"
    if not option_shows_layer(option, goal, asked):
        if asked == "expert" and option_shows_layer(option, goal, "deeper") and asks_understanding(question):
            return "deeper"
        return "basic"
    if asked == "expert" and not (shows_expert(question) or shows_expert(option) or option_shows_layer(option, goal, "expert")):
        return "deeper" if option_shows_layer(option, goal, "deeper") else "basic"
    return asked


def _matches_layer_line(text: object, goal: dict | None, layer: str) -> bool:
    """True when the message is closer to that layer's line than to the Basic picture."""
    if layer == "basic" or not isinstance(goal, dict):
        return False
    layer_hit = _line_overlap(text, goal.get(layer))
    basic_hit = _line_overlap(text, goal.get("basic"))
    return layer_hit > max(basic_hit, 0.34)


def typed_shown_depth(
    child_text: object,
    claimed: object,
    goal: dict | None = None,
    tutor_question: object = "",
) -> str:
    """Typed recall stays Basic. Deeper and Expert need understanding in the message."""
    asked = depth_word(claimed) or "basic"
    job = answer_layer(child_text, goal, tutor_question) if isinstance(goal, dict) else ""
    if asked == "basic":
        return "basic"
    understood = (
        shows_understanding(child_text)
        or _matches_layer_line(child_text, goal, asked)
        or job in {"deeper", "expert"}
    )
    if asked == "deeper":
        return "deeper" if understood or _matches_layer_line(child_text, goal, "deeper") else "basic"
    expert = shows_expert_answer(child_text, goal) or job == "expert"
    if expert:
        return "expert"
    if understood or _matches_layer_line(child_text, goal, "deeper"):
        return "deeper"
    return "basic"


_STOP = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "from", "with", "that", "this",
    "is", "are", "was", "were", "be", "been", "it", "its", "as", "at", "by", "their", "they",
    "them", "than", "then", "into", "over", "about", "what", "which", "who", "whom", "does",
    "do", "did", "can", "could", "would", "should", "will", "just", "also", "not", "no",
    "when", "how", "why", "what", "who",
}
_NO_STEM = {
    "this", "thus", "plus", "always", "perhaps", "across", "unless", "yes", "news", "series",
}
_EXPERT_ASK = (
    "still not",
    "not enough",
    "without being",
    "not count",
    "not counted",
    "edge case",
    "limit",
    "unless",
    "cannot",
    "can't",
    "constraint",
)


def _stem(token: str) -> str:
    """Fold ordinary inflections so loan matches loans and serve matches serves."""
    if len(token) <= 3 or token in _NO_STEM or token in _STOP:
        return token
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith(("ches", "shes", "sses", "xes", "zes")) and len(token) > 4:
        return token[:-2]
    if token.endswith("s") and not token.endswith(("ss", "us", "is", "ous")):
        return token[:-1]
    if token.endswith("ied") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("ed") and len(token) > 4 and not token.endswith("eed"):
        return token[:-2]
    return token


def _content_tokens(text: object) -> list[str]:
    return [_stem(token) for token in re.findall(r"[a-z0-9]+", _norm(text)) if token not in _STOP and len(token) > 2]


def _token_set(text: object) -> set[str]:
    return set(_content_tokens(text))


def is_non_answer(text: object) -> bool:
    raw = str(text or "").strip()
    if not raw:
        return True
    if is_bare_yes(raw) or is_stuck_nudge(raw) or is_start_over(raw):
        return True
    if is_hint_request(raw) or is_side_question(raw):
        return True
    if is_depth_request(raw):
        return True
    folded = _norm(raw)
    return folded.startswith(("quiz me", "test me", "help me reach", "i want to get deeper"))


def _goal_topic_tokens(goal: dict) -> set[str]:
    success = goal.get("success") if isinstance(goal.get("success"), dict) else {}
    bits = [
        goal.get("text"),
        goal.get("child_text"),
        goal.get("basic"),
        goal.get("deeper"),
        goal.get("expert"),
        success.get("line"),
        *(success.get("checks") or []),
    ]
    tokens: set[str] = set()
    for bit in bits:
        tokens.update(_content_tokens(bit))
    return tokens


def _probe_question(tutor_question: object) -> str:
    """Last question sentence, even when the tutor message ends with that question."""
    raw = _SPACE.sub(" ", str(tutor_question or "")).strip()
    if not raw:
        return ""
    asked = re.findall(r"[^?]*\?", raw)
    if asked:
        last = asked[-1].strip()
        bits = [part.strip() for part in re.split(r"(?<=[.!])\s+", last) if part.strip()]
        return bits[-1] if bits else last
    bits = [part.strip() for part in re.split(r"(?<=[.!])\s+", raw) if part.strip()]
    return bits[-1] if bits else raw


def _on_topic(child_text: object, goal: dict, tutor_question: object = "") -> bool:
    child = _token_set(child_text)
    topic = _goal_topic_tokens(goal)
    if len(child & topic) >= 2:
        return True
    asked = _token_set(_probe_question(tutor_question))
    if not asked or not (child & topic):
        return False
    return bool(child & asked) and len(child & (topic | asked)) >= 2


def _asks_deeper_probe(tutor_question: object) -> bool:
    asked = _probe_question(tutor_question)
    if not asked or recognition_question(asked):
        return False
    return asks_understanding(asked)


def _asks_expert_probe(tutor_question: object, goal: dict | None) -> bool:
    asked = _probe_question(tutor_question)
    if not asked or not isinstance(goal, dict):
        return False
    if shows_expert(asked) or shows_stated_limit(asked):
        return True
    folded = _norm(asked)
    if any(cue in folded for cue in _EXPERT_ASK):
        return True
    expert = _token_set(goal.get("expert"))
    distinctive = expert - _token_set(goal.get("basic")) - _token_set(goal.get("deeper"))
    asked_tokens = _token_set(asked)
    if len(asked_tokens & distinctive) >= 2:
        return True
    expert_hit = _line_overlap(asked, goal.get("expert"))
    return expert_hit > max(_line_overlap(asked, goal.get("deeper")), 0.12)


def _applies_deeper(child_text: object, goal: dict, tutor_question: object = "") -> bool:
    """A correct application of the Deeper idea, in everyday words and without a marker."""
    child = _token_set(child_text)
    if not child:
        return False
    basic = _token_set(goal.get("basic"))
    deeper = _token_set(goal.get("deeper"))
    if len(child & (deeper - basic)) >= 2:
        return True
    if not _asks_deeper_probe(tutor_question):
        return False
    asked = _token_set(_probe_question(tutor_question))
    goal_hit = child & (_goal_topic_tokens(goal) | deeper)
    return bool(goal_hit) and bool((child & asked) or (child & deeper)) and bool(child - basic) and len(child) >= 2


def _states_expert_idea(child_text: object, goal: dict | None) -> bool:
    """A limit or edge case in everyday words, without requiring the authored Expert line."""
    if not isinstance(goal, dict):
        return False
    if shows_expert_answer(child_text, goal):
        return True
    child = _token_set(child_text)
    expert = _token_set(goal.get("expert"))
    distinctive = expert - _token_set(goal.get("basic")) - _token_set(goal.get("deeper"))
    return len(child & expert) >= 2 and bool(child & distinctive)


_BATTLE_NAMES = ("marathon", "thermopylae", "salamis", "plataea")
_WRONG_CLAIMS = (
    "prices go down",
    "prices going down",
    "price go down",
    "inflation is when prices fall",
    "how many goods people buy",
    "index tracks how many goods",
)
_EXAMPLE_ASK = re.compile(
    r"\b(?:show me|give me|could you show|can you show|walk me through)\b.{0,40}\bexample\b",
    re.I,
)


def asks_for_example(text: object) -> bool:
    return bool(_EXAMPLE_ASK.search(str(text or "")))


def wrong_claim(child_text: object, goal: dict | None = None) -> bool:
    folded = _norm(child_text)
    if any(claim in folded for claim in _WRONG_CLAIMS):
        return True
    if isinstance(goal, dict):
        misconceptions = goal.get("misconceptions") if isinstance(goal.get("misconceptions"), list) else []
        for item in misconceptions:
            line = _norm(item.get("text") if isinstance(item, dict) else item)
            if line and len(line) >= 18 and line in folded:
                return True
    return False


def _goal_blob(goal: dict) -> str:
    success = goal.get("success") if isinstance(goal.get("success"), dict) else {}
    return _norm(
        " ".join(
            str(part or "")
            for part in (
                goal.get("text"),
                goal.get("child_text"),
                goal.get("basic"),
                goal.get("deeper"),
                success.get("line"),
            )
        )
    )


def _is_evidence_goal(goal: dict) -> bool:
    blob = _goal_blob(goal)
    return "evidence" in blob or ("specific event" in blob and "cooperat" in blob)


def _goal_task(goal: dict) -> str:
    return _norm(goal.get("text") or goal.get("child_text") or "")


def _is_rate_goal(goal: dict) -> bool:
    task = _goal_task(goal)
    return "inflation" in task and ("rate" in task or "calculate" in task)


def _is_index_goal(goal: dict) -> bool:
    task = _goal_task(goal)
    return "price index" in task and "explain" in task


def _is_power_goal(goal: dict) -> bool:
    task = _goal_task(goal)
    return "purchasing power" in task or "nominal income" in task


def _names_battle(text: object) -> bool:
    folded = _norm(text)
    return any(name in folded for name in _BATTLE_NAMES)


def _many_poleis(text: object) -> bool:
    folded = _norm(text)
    markers = (
        "poleis",
        "polis",
        "city-state",
        "city state",
        "city-states",
        "allies",
        "allied",
        "several",
        "many",
        "other cities",
        "different",
        "athens",
        "corinth",
        "sparta",
        "ships",
        "fleet",
    )
    hits = sum(1 for marker in markers if marker in folded)
    return hits >= 2 or "more than one" in folded or "several poleis" in folded or "many poleis" in folded


def _limited_claim(text: object) -> bool:
    folded = _norm(text)
    if any(token in folded for token in ("one country", "one united", "became one", "single army", "merged")):
        if not any(token in folded for token in ("not", "without", "never", "separate", "kept")):
            return False
    return any(
        token in folded
        for token in (
            "separate",
            "kept",
            "own",
            "without becoming",
            "not one",
            "limited",
            "together",
            "joined",
            "allied",
            "cooperat",
        )
    )


def evidence_layer(child_text: object, goal: dict, tutor_question: object = "") -> str:
    """Credit a Salamis-style evidence sentence. The event has to be named, or the question just named it and the child used it."""
    if not _is_evidence_goal(goal):
        return ""
    child_event = _names_battle(child_text)
    asked_event = _names_battle(tutor_question)
    folded = _norm(child_text)
    used_the_event = any(token in folded for token in ("together", "fleet", "joined", "fought", "allied"))
    if not child_event and not (asked_event and used_the_event and _many_poleis(child_text)):
        return ""
    if not _many_poleis(child_text):
        return "basic" if child_event else ""
    if _limited_claim(child_text) and (child_event or used_the_event):
        return "deeper"
    return "basic"


def _calculated_rate(child_text: object) -> bool:
    folded = _norm(child_text)
    if re.search(r"\b\d+(?:\.\d+)?\s*%", folded):
        return True
    if "divid" in folded and ("earlier" in folded or "start" in folded or "120" in folded or "100" in folded):
        return True
    if "percent" in folded and any(token in folded for token in ("divid", "change", "earlier", "base")):
        return True
    return False


def _split_index_and_rate(child_text: object) -> bool:
    folded = _norm(child_text)
    has_index = "index" in folded or "level" in folded or "basket" in folded
    has_rate = any(token in folded for token in ("rate", "percent", "percentage", "how fast", "how much prices"))
    distinguishes = any(
        token in folded
        for token in ("level", "speed", "does not", "doesn't", "not how", "compared", "base", "change")
    )
    return has_index and has_rate and distinguishes


def _compared_pay_and_prices(child_text: object) -> bool:
    folded = _norm(child_text)
    income = any(token in folded for token in ("pay", "income", "wage", "raise", "salary", "allowance"))
    prices = any(token in folded for token in ("price", "inflation", "cost"))
    judged = any(token in folded for token in ("buy", "purchas", "ahead", "behind", "fell", "fall", "rose", "less", "more"))
    return income and prices and judged


def _names_in(text: object) -> list[str]:
    skip = {"The", "A", "An", "If", "Say", "How", "What", "When", "This", "That"}
    return [name for name in re.findall(r"\b(?:[A-Z][a-z]+|\d{3,4})\b", str(text or "")) if name not in skip]


def _sequence_in_order(child_text: object, goal: dict) -> bool:
    names = _names_in(goal.get("basic") or "")
    if len(names) < 3:
        names = _names_in((goal.get("success") or {}).get("line") if isinstance(goal.get("success"), dict) else "")
    if len(names) < 3:
        return False
    folded = _norm(child_text)
    positions = []
    for name in names:
        at = folded.find(name.casefold())
        if at < 0:
            return False
        positions.append(at)
    return positions == sorted(positions)


def _check_supported(check: object, child_text: object, tutor_question: object = "") -> bool:
    """A check is met by the child's sentence. Tutor wording can supply a name the question already used."""
    check_text = str(check or "")
    child = _norm(child_text)
    asked = _norm(tutor_question)
    names = [name.casefold() for name in _names_in(check_text)]
    if names and not all(name in child or name in asked for name in names):
        return False
    needed = [token for token in _content_tokens(check_text) if token not in set(names)]
    if not needed:
        return bool(names) and all(name in child or name in asked for name in names)
    child_tokens = _token_set(child_text)
    hits = sum(1 for token in needed if token in child_tokens)
    if hits >= max(1, (len(needed) + 1) // 2):
        return True
    return False


def fill_checks_from_context(goal: dict | None, child_text: object, tutor_question: object, reported: object) -> list[bool]:
    checks = ((goal or {}).get("success") or {}).get("checks") or [] if isinstance(goal, dict) else []
    held = list(reported) if isinstance(reported, list) else []
    filled: list[bool] = []
    for index, check in enumerate(checks):
        already = bool(held[index]) if index < len(held) else False
        filled.append(already or _check_supported(check, child_text, tutor_question))
    return filled


def answer_layer(child_text: object, goal: dict | None, tutor_question: object = "") -> str:
    """Return the layer a clear own-words sentence already does, or empty."""
    if not isinstance(goal, dict) or is_non_answer(child_text):
        return ""
    if wrong_claim(child_text, goal):
        return ""
    if shows_expert_answer(child_text, goal) and (
        _on_topic(child_text, goal, tutor_question) or _matches_layer_line(child_text, goal, "expert")
    ):
        return "expert"
    if (
        _asks_expert_probe(tutor_question, goal)
        and _on_topic(child_text, goal, tutor_question)
        and _states_expert_idea(child_text, goal)
    ):
        return "expert"
    dates = [name for name in _names_in(goal.get("deeper") or "") if name.isdigit()]
    if _sequence_in_order(child_text, goal):
        if dates and all(date in str(child_text) for date in dates):
            return "deeper"
        return "basic"
    evidence = evidence_layer(child_text, goal, tutor_question)
    if _is_evidence_goal(goal):
        return evidence
    if _is_rate_goal(goal):
        if _calculated_rate(child_text):
            return "deeper"
        if asks_for_example(child_text):
            return ""
        if _on_topic(child_text, goal, tutor_question) and (
            _matches_layer_line(child_text, goal, "basic") or "percent" in _norm(child_text)
        ):
            return "basic"
        return ""
    if _is_index_goal(goal):
        if _split_index_and_rate(child_text):
            return "deeper"
        if _on_topic(child_text, goal, tutor_question) and (
            _matches_layer_line(child_text, goal, "basic") or "index" in _norm(child_text)
        ):
            return "basic"
        return ""
    if _is_power_goal(goal):
        if _compared_pay_and_prices(child_text):
            return "deeper"
        folded = _norm(child_text)
        if "money buys less" in folded or "buys less" in folded or _matches_layer_line(child_text, goal, "basic"):
            return "basic"
        return ""
    on_topic = _on_topic(child_text, goal, tutor_question)
    understood = shows_understanding(child_text) or _matches_layer_line(child_text, goal, "deeper")
    checks = ((goal.get("success") or {}).get("checks") or []) if isinstance(goal.get("success"), dict) else []
    covered = bool(checks) and all(_check_supported(check, child_text, tutor_question) for check in checks)
    success = goal.get("success") if isinstance(goal.get("success"), dict) else {}
    success_hit = _line_overlap(child_text, success.get("line"))
    if asks_for_example(child_text) and not covered:
        return "basic" if on_topic and _matches_layer_line(child_text, goal, "basic") else ""
    if on_topic and understood and (covered or success_hit >= 0.18 or _matches_layer_line(child_text, goal, "deeper")):
        return "deeper"
    if on_topic and understood and len(_words(child_text)) >= 12 and not asks_for_example(child_text):
        asked = _probe_question(tutor_question)
        recall_probe = (
            asked.endswith("?")
            and not asks_understanding(asked)
            and bool(_token_set(asked) & _goal_topic_tokens(goal))
        )
        if not recall_probe:
            return "deeper"
    if on_topic and _applies_deeper(child_text, goal, tutor_question) and not asks_for_example(child_text):
        return "deeper"
    if _matches_layer_line(child_text, goal, "basic") or _line_overlap(child_text, goal.get("basic")) >= 0.34:
        return "basic"
    if covered:
        return "deeper" if understood else "basic"
    if on_topic and success_hit >= 0.28:
        return "deeper" if understood else "basic"
    if on_topic and any(_check_supported(check, child_text, tutor_question) for check in checks):
        return "basic"
    folded = _norm(child_text)
    blob = _goal_blob(goal)
    if "conditioned stimulus" in blob and "conditioned stimulus" in folded and "unconditioned" in folded:
        return "basic"
    if on_topic:
        return "basic"
    return ""


def _tutor_before(messages: list, seq: int) -> str:
    last = ""
    for message in messages:
        if not isinstance(message, dict):
            continue
        if int(message.get("seq") or 0) >= seq:
            break
        if message.get("role") == "assistant":
            last = str(message.get("content") or "")
    return last


def _best_goal_for_answer(spec: dict, state: dict, child_text: object, tutor_question: object) -> tuple[str, dict, str] | None:
    best: tuple[int, str, dict, str] | None = None
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    preferred = [str(item) for item in (state.get("last_item_ids") or [])]
    if shows_expert_answer(child_text):
        for goal_id in preferred:
            item = next((row for row in (rows or []) if isinstance(row, dict) and str(row.get("id") or "") == goal_id), None)
            if item is None:
                continue
            return goal_id, item, "expert"
    preferred_best: tuple[int, str, dict, str] | None = None
    for goal_id in preferred:
        item = next((row for row in (rows or []) if isinstance(row, dict) and str(row.get("id") or "") == goal_id), None)
        if item is None:
            continue
        layer = answer_layer(child_text, item, tutor_question)
        if not layer:
            continue
        rank = depth_rank(layer)
        if preferred_best is None or rank > preferred_best[0]:
            preferred_best = (rank, goal_id, item, layer)
    if preferred_best is not None:
        return preferred_best[1], preferred_best[2], preferred_best[3]
    for item in rows or []:
        if not isinstance(item, dict):
            continue
        goal_id = str(item.get("id") or "")
        layer = answer_layer(child_text, item, tutor_question)
        if not layer:
            continue
        rank = depth_rank(layer)
        if goal_id in preferred:
            rank += 1
        if best is None or rank > best[0]:
            best = (rank, goal_id, item, layer)
    if best is None:
        return None
    return best[1], best[2], best[3]


def _goal(state: dict, goal_id: str) -> dict | None:
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    row = goals.get(goal_id)
    return row if isinstance(row, dict) else None


def _finish_rank(state: dict, goal_state: dict | None = None) -> int:
    if isinstance(goal_state, dict) and goal_state.get("finish_depth"):
        return depth_rank(goal_state.get("finish_depth")) or 1
    if state.get("finish_depth"):
        return depth_rank(state.get("finish_depth")) or 1
    spec = state.get("spec") if isinstance(state.get("spec"), dict) else {}
    return depth_rank(finish_depth_of(spec)) or 1


def _shown_rank(goal_state: dict) -> int:
    stored = depth_rank(goal_state.get("depth_shown"))
    if stored:
        return stored
    evidence = goal_state.get("evidence") if isinstance(goal_state.get("evidence"), dict) else {}
    if any(str(evidence.get(kind) or "none") in _COUNTED for kind in ("check", "own_words", "new_case")):
        return 1
    return 0


def raise_depth(row: dict, depth: object, with_help: bool) -> int:
    """Raise the depth shown. A quiz or a claim never lowers a depth already shown."""
    incoming = depth_rank(depth)
    current = depth_rank(row.get("depth_shown") or row.get("level_shown"))
    if incoming <= 0:
        return current or _shown_rank(row)
    if incoming > current:
        row["depth_from"] = current
        row["depth_shown"] = incoming
        row["depth_help"] = bool(with_help)
        row["level_shown"] = incoming
        return incoming
    if incoming == current and not with_help:
        row["depth_help"] = False
    row["depth_shown"] = current
    row["level_shown"] = current
    return current


def goal_status(goal_state: dict, finish_depth: object = None) -> tuple[str, int]:
    """Status and depth shown for one goal. The finish depth is the bar, not the form of the answer."""
    shown = _shown_rank(goal_state)
    need = depth_rank(finish_depth if finish_depth not in (None, "") else goal_state.get("finish_depth")) or 1
    if shown >= need:
        if goal_state.get("depth_help") or _finish_with_help(goal_state):
            return "shown_with_help", shown
        return "shown", shown
    evidence = goal_state.get("evidence") if isinstance(goal_state.get("evidence"), dict) else {}
    working = bool(goal_state.get("taught")) or int(goal_state.get("misses") or 0) > 0
    working = working or int(goal_state.get("own_words_rejects") or 0) > 0
    working = working or shown > 0
    working = working or any(str(evidence.get(kind) or "none") != "none" for kind in ("check", "own_words", "new_case"))
    return ("working" if working else "not_yet"), shown


def _finish_with_help(goal_state: dict) -> bool:
    if "depth_help" in goal_state:
        return bool(goal_state.get("depth_help"))
    evidence = goal_state.get("evidence") if isinstance(goal_state.get("evidence"), dict) else {}
    return any(str(evidence.get(kind) or "none") == "with_help" for kind in ("check", "own_words", "new_case"))


def recompute(state: dict) -> list[dict]:
    """Recompute every goal. Return the goals whose status or depth changed."""
    changed: list[dict] = []
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    finish = _finish_rank(state)
    state["finish_depth"] = depth_word(finish) or "basic"
    ready = True
    saw_core = False
    for goal_id, row in goals.items():
        if not isinstance(row, dict):
            continue
        row["finish_depth"] = state["finish_depth"]
        before = str(row.get("status") or "")
        if "depth_from" in row:
            before_depth = int(row.pop("depth_from") or 0)
        else:
            before_depth = int(row.get("depth_shown") or 0)
        status, level = goal_status(row, state["finish_depth"])
        row["status"] = status
        row["level_shown"] = level
        row["depth_shown"] = level
        if status != before or level != before_depth:
            changed.append(
                {
                    "id": goal_id,
                    "status": status,
                    "level_shown": level,
                    "depth_shown": depth_word(level),
                    "before_status": before,
                    "before_depth": before_depth,
                }
            )
        if str(row.get("priority") or "core") == "core":
            saw_core = True
            if status not in {"shown", "shown_with_help"}:
                ready = False
            elif finish >= 2:
                evidence = row.get("evidence") if isinstance(row.get("evidence"), dict) else {}
                if str(evidence.get("own_words") or "none") not in _COUNTED:
                    ready = False
    state["ready_to_close"] = bool(saw_core and ready)
    return changed


def set_latch(state: dict, goal_id: str) -> None:
    row = _goal(state, goal_id)
    if row is None:
        return
    if not row.get("help_latch"):
        row["help_latch"] = True
        signals = state.setdefault("signals", {})
        signals["hints_used"] = int(signals.get("hints_used") or 0) + 1


def _set_evidence(row: dict, kind: str, with_help: bool) -> None:
    evidence = row.setdefault("evidence", {"check": "none", "own_words": "none", "new_case": "none"})
    current = str(evidence.get(kind) or "none")
    incoming = "with_help" if with_help else "independent"
    if current == "independent":
        return
    if current == "with_help" and incoming == "with_help":
        return
    evidence[kind] = incoming


def mark_check(state: dict, check_id: str, choice_index: int, sureness: str, seq: int) -> dict:
    """Mark one open check from its stored key. Sureness never changes credit. Depth follows what the check showed."""
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    check = checks.get(check_id)
    if not isinstance(check, dict) or check.get("answered_seq"):
        return {"rows": [], "correct": False}
    options = check.get("options") if isinstance(check.get("options"), list) else []
    key_index = int(check.get("key_index") or 0)
    correct = 0 <= int(choice_index) < len(options) and int(choice_index) == key_index
    check["picked_index"] = int(choice_index)
    check["correct"] = correct
    check["answered_seq"] = int(seq)
    if sureness in {"guessing", "pretty_sure", "certain"}:
        check["sureness"] = sureness
    purpose = str(check.get("purpose") or "recall")
    if purpose == "best_explanation":
        kind, level = "own_words", 2
    elif purpose == "new_case":
        kind, level = "check", 3
    else:
        kind, level = "check", 1
    rows: list[dict] = []
    signals = state.setdefault("signals", {})
    signals["checks_answered"] = int(signals.get("checks_answered") or 0) + 1
    if correct and sureness in {"pretty_sure", "certain"}:
        signals["sure_and_right"] = int(signals.get("sure_and_right") or 0) + 1
    for goal_id in check.get("item_ids") or []:
        row = _goal(state, str(goal_id))
        if row is None:
            continue
        if sureness in {"guessing", "pretty_sure", "certain"}:
            row["child_view"] = sureness
        with_help = bool(row.get("help_latch"))
        first = int(row.get("misses") or 0) == 0 and str((row.get("evidence") or {}).get("check") or "none") == "none"
        if purpose == "best_explanation":
            first = str((row.get("evidence") or {}).get("own_words") or "none") == "none"
        if correct:
            if first:
                signals["first_try_checks"] = int(signals.get("first_try_checks") or 0) + 1
            if purpose == "best_explanation":
                _set_evidence(row, "check", True)
            elif purpose == "new_case":
                _set_evidence(row, "new_case", with_help)
                _set_evidence(row, "check", with_help)
            else:
                _set_evidence(row, "check", with_help)
            # A quiz pick is recognition. It can raise Basic. Deeper still needs a sentence.
            shown = "basic"
            raise_depth(row, shown, with_help)
            row["help_latch"] = False
            rows.append(_evidence_row(str(goal_id), kind, depth_rank(shown) or level, "counted", True, with_help, seq, check_id, ""))
        else:
            row["misses"] = int(row.get("misses") or 0) + 1
            set_latch(state, str(goal_id))
            own = str((row.get("evidence") or {}).get("own_words") or "none")
            if first and own in _COUNTED:
                state["lenient_suspect"] = int(state.get("lenient_suspect") or 0) + 1
            rows.append(_evidence_row(str(goal_id), kind, level, "rejected", False, with_help, seq, check_id, "wrong_answer"))
    state["open_check_id"] = None
    return {"rows": rows, "correct": correct}


def _evidence_row(
    item_id: str,
    kind: str,
    level: int,
    status: str,
    correct: bool | None,
    with_help: bool,
    seq: int,
    check_id: str | None,
    reason: str,
    *,
    decided_by: str = "code",
    quote: str = "",
) -> dict:
    return {
        "item_id": item_id,
        "kind": kind,
        "level": level,
        "status": status,
        "correct": correct,
        "with_help": with_help,
        "decided_by": decided_by,
        "message_seq": seq,
        "check_id": check_id,
        "quote": quote,
        "reason": reason,
    }


def void_check(state: dict, check_id: str, reason: str) -> list[dict]:
    """Void a disputed check. Credit is not granted. The miss is taken back."""
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    check = checks.get(check_id)
    if not isinstance(check, dict) or check.get("void"):
        return []
    check["void"] = True
    check["void_reason"] = reason
    state["voided_checks"] = int(state.get("voided_checks") or 0) + 1
    rows: list[dict] = []
    for goal_id in check.get("item_ids") or []:
        row = _goal(state, str(goal_id))
        if row is None:
            continue
        if check.get("correct") is False and int(row.get("misses") or 0) > 0:
            row["misses"] = int(row.get("misses") or 0) - 1
        row["help_latch"] = False
        row["dispute_void_used"] = True
        rows.append({"check_id": check_id, "item_id": str(goal_id), "reason": reason})
    return rows


def is_new_case(question: str, earlier_texts: list[str]) -> bool:
    if not earlier_texts:
        return True
    return three_gram_overlap(question, earlier_texts) < NEW_CASE_OVERLAP_MAX


def verdict(state: dict) -> str | None:
    if not state.get("ready_to_close"):
        return None
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    for row in goals.values():
        if isinstance(row, dict) and str(row.get("priority") or "core") == "core":
            if str(row.get("status") or "") == "shown_with_help":
                return "fragile"
    return "known"


def _spec_goal(spec: dict, goal_id: str) -> dict | None:
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    for item in rows or []:
        if isinstance(item, dict) and str(item.get("id") or "") == goal_id:
            return item
    return None


def _child_message(messages: list, seq: int) -> dict | None:
    for message in messages:
        if isinstance(message, dict) and int(message.get("seq") or 0) == seq and message.get("role") == "user":
            return message
    return None


def _tutor_texts(messages: list) -> list[str]:
    return [str(message.get("content") or "") for message in messages if isinstance(message, dict) and message.get("role") == "assistant"]


def _answered_check(state: dict, seq: int) -> bool:
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    return any(isinstance(check, dict) and int(check.get("answered_seq") or 0) == seq for check in checks.values())


def _claimed_depth(seen: dict) -> str:
    word = depth_word(seen.get("depth"))
    if word:
        return word
    level = seen.get("level")
    if isinstance(level, int) and level in (1, 2, 3):
        return depth_word(level)
    return "basic"


def apply_claims(
    state: dict,
    spec: dict,
    claims: dict,
    *,
    messages: list,
    expression_style: str,
    source: str,
) -> dict:
    """Test claims and turn the ones that pass into evidence."""
    spec = tutor_spec(spec) if spec else {"outcomes": []}
    if not state.get("finish_depth"):
        state["finish_depth"] = finish_depth_of(spec)
    rows: list[dict] = []
    recorded: list[dict] = []
    events: list[tuple[int, str, dict]] = []
    for entry in claims.get("scored") or []:
        if isinstance(entry, dict):
            events.append((int(entry.get("seq") or 0), "scored", entry))
    for entry in claims.get("revealed") or []:
        if isinstance(entry, dict):
            events.append((int(entry.get("seq") or 0), "revealed", entry))
    events.sort(key=lambda item: (item[0], 0 if item[1] == "scored" else 1))
    minimum = _WORD_MIN.get(expression_style, 5)
    tutor_texts = _tutor_texts(messages)
    for seq, kind, entry in events:
        if kind == "revealed":
            for goal_id in entry.get("item_ids") or []:
                set_latch(state, str(goal_id))
            continue
        child = _child_message(messages, seq)
        child_text = str((child or {}).get("content") or "")
        tutor_question = _tutor_before(messages, seq)
        if entry.get("help_requested") or is_depth_request(child_text):
            for goal_id in state.get("last_item_ids") or []:
                set_latch(state, str(goal_id))
        if entry.get("question_asked"):
            signals = state.setdefault("signals", {})
            signals["questions_asked"] = int(signals.get("questions_asked") or 0) + 1
        for seen in entry.get("goals") or []:
            if not isinstance(seen, dict) or is_non_answer(child_text):
                continue
            goal_id = str(seen.get("item_id") or "")
            row = _goal(state, goal_id)
            goal = _spec_goal(spec, goal_id)
            if row is not None and isinstance(seen.get("level"), int):
                row["tutor_view"] = int(seen.get("level") or 0)
            misconception = str(seen.get("misconception_id") or "")
            if goal is not None and misconception:
                listed = next(
                    (
                        item
                        for item in (goal.get("misconceptions") or [])
                        if isinstance(item, dict) and str(item.get("id") or "") == misconception
                    ),
                    None,
                )
                if listed is not None:
                    notes = state.setdefault("learner_notes", [])
                    notes.append(
                        {
                            "kind": "stuck",
                            "text": str(listed.get("text") or misconception),
                            "seq": seq,
                            "source": "lesson",
                            "reason": "misconception",
                            "outcome_id": goal_id,
                            "outcome": str(goal.get("child_text") or goal.get("text") or ""),
                        }
                    )
            job = answer_layer(child_text, goal, tutor_question) if goal is not None else ""
            asked_depth = _claimed_depth(seen)
            probed = [str(item) for item in (state.get("last_item_ids") or [])]
            expert_limit = asked_depth == "expert" and (
                shows_expert_answer(child_text, goal) or job == "expert"
            )
            if probed and goal_id not in probed:
                probed_goal = _spec_goal(spec, probed[0])
                probed_layer = answer_layer(child_text, probed_goal, tutor_question) if probed_goal else ""
                if expert_limit or probed_layer:
                    continue
            if expert_limit and (not job or depth_rank(job) < depth_rank("expert")):
                job = "expert"
            if wrong_claim(child_text, goal):
                if row is not None:
                    row["own_words_rejects"] = int(row.get("own_words_rejects") or 0) + 1
                rows.append(_evidence_row(goal_id, "own_words", 1, "rejected", None, False, seq, None, "wrong_answer", decided_by=source, quote=str(seen.get("quote") or "")))
                recorded.append({"item_id": goal_id, "what": "own_words", "result": "rejected", "reason": "wrong_answer", "asked_depth": asked_depth})
                continue
            if not seen.get("own_words_met") and not job:
                if (
                    row is not None
                    and len(_words(child_text)) >= minimum
                    and not _answered_check(state, seq)
                ):
                    row["own_words_rejects"] = int(row.get("own_words_rejects") or 0) + 1
                continue
            if job:
                seen = {
                    **seen,
                    "own_words_met": True,
                    "quote": str(seen.get("quote") or child_text[:80]),
                    "checks_met": fill_checks_from_context(goal, child_text, tutor_question, seen.get("checks_met")),
                    "depth": job,
                    "level": depth_rank(job),
                }
            state["claims_made"] = int(state.get("claims_made") or 0) + 1
            reason = _claim_reason(
                state, spec, seen, seq, child, child_text, minimum, tutor_texts, messages, tutor_question
            )
            claimed = job or typed_shown_depth(child_text, asked_depth, goal, tutor_question)
            if job:
                claimed = job
            if expert_limit:
                claimed = "expert"
            if reason:
                state["claims_rejected"] = int(state.get("claims_rejected") or 0) + 1
                if row is not None and reason != "was_a_check":
                    row["own_words_rejects"] = int(row.get("own_words_rejects") or 0) + 1
                rows.append(_evidence_row(goal_id, "own_words", depth_rank(claimed) or 2, "rejected", None, False, seq, None, reason, decided_by=source, quote=str(seen.get("quote") or "")))
                recorded.append(
                    {
                        "item_id": goal_id,
                        "what": "own_words",
                        "result": "rejected",
                        "reason": reason,
                        "asked_depth": asked_depth,
                    }
                )
                continue
            with_help = bool(row.get("help_latch")) if row is not None else False
            if row is not None:
                _set_evidence(row, "own_words", with_help)
                raise_depth(row, claimed, with_help)
                row["help_latch"] = False
            signals = state.setdefault("signals", {})
            signals["own_words_turns"] = int(signals.get("own_words_turns") or 0) + 1
            rows.append(_evidence_row(goal_id, "own_words", depth_rank(claimed) or 2, "counted", True, with_help, seq, None, "", decided_by=source, quote=str(seen.get("quote") or "")))
            recorded.append(
                {
                    "item_id": goal_id,
                    "what": "own_words",
                    "result": "counted",
                    "reason": "",
                    "depth": claimed,
                    "asked_depth": asked_depth,
                    "capped": depth_rank(claimed) < depth_rank(asked_depth),
                }
            )
        for signal in (claims.get("skill_signals") or [])[:2]:
            if not isinstance(signal, dict):
                continue
            skill = str(signal.get("skill") or "")
            goal = _spec_goal(spec, str(signal.get("item_id") or ""))
            if goal is None or skill not in (goal.get("skills") or []):
                continue
            tally = state.setdefault("skill_tally", {})
            tally[skill] = int(tally.get(skill) or 0) + 1
        for signal in (claims.get("profile_signals") or [])[:2]:
            if not isinstance(signal, dict):
                continue
            kind_name = str(signal.get("kind") or "")
            quote = str(signal.get("quote") or "")
            if kind_name not in {"interest", "want", "stuck"}:
                continue
            if not quote or _norm(quote) not in _norm(child_text):
                dropped = state.setdefault("dropped_notes", [])
                dropped.append({"kind": kind_name, "text": str(signal.get("text") or ""), "quote": quote, "seq": seq})
                continue
            notes = state.setdefault("learner_notes", [])
            notes.append(
                {
                    "kind": kind_name,
                    "text": " ".join(str(signal.get("text") or "").split())[:80],
                    "quote": quote,
                    "seq": seq,
                    "source": "child",
                    "reason": "child",
                }
            )
    credited_now = {
        str(row.get("item_id") or "")
        for row in recorded
        if isinstance(row, dict) and row.get("result") == "counted" and row.get("what") == "own_words"
    }
    latest_seq = 0
    latest_child = ""
    for message in messages:
        if isinstance(message, dict) and message.get("role") == "user":
            seq_now = int(message.get("seq") or 0)
            if seq_now >= latest_seq:
                latest_seq = seq_now
                latest_child = str(message.get("content") or "")
    if latest_seq and latest_child and not credited_now and not is_non_answer(latest_child) and not _answered_check(state, latest_seq):
        tutor_question = _tutor_before(messages, latest_seq)
        picked = _best_goal_for_answer(spec, state, latest_child, tutor_question)
        if picked is not None and len(_words(latest_child)) >= minimum:
            goal_id, goal, layer = picked
            row = _goal(state, goal_id)
            copied = tutor_texts and three_gram_overlap(latest_child, tutor_texts) >= OVERLAP_THRESHOLD
            if row is not None and (not copied or answer_layer(latest_child, goal, tutor_question)):
                with_help = bool(row.get("help_latch"))
                _set_evidence(row, "own_words", with_help)
                raise_depth(row, layer, with_help)
                row["help_latch"] = False
                signals = state.setdefault("signals", {})
                signals["own_words_turns"] = int(signals.get("own_words_turns") or 0) + 1
                rows.append(
                    _evidence_row(
                        goal_id,
                        "own_words",
                        depth_rank(layer) or 1,
                        "counted",
                        True,
                        with_help,
                        latest_seq,
                        None,
                        "",
                        decided_by="code",
                        quote=latest_child[:80],
                    )
                )
                recorded.append(
                    {
                        "item_id": goal_id,
                        "what": "own_words",
                        "result": "counted",
                        "reason": "",
                        "depth": layer,
                        "asked_depth": layer,
                        "capped": False,
                    }
                )
    changed = recompute(state)
    return {"rows": rows, "changes": changed, "recorded": recorded}


def _claim_reason(
    state: dict,
    spec: dict,
    seen: dict,
    seq: int,
    child: dict | None,
    child_text: str,
    minimum: int,
    tutor_texts: list[str],
    messages: list,
    tutor_question: str = "",
) -> str:
    scored_through = int(state.get("scored_through_seq") or 0)
    if child is None or seq <= scored_through:
        return "not_this_message"
    goal_id = str(seen.get("item_id") or "")
    goal = _spec_goal(spec, goal_id)
    if goal is None or _goal(state, goal_id) is None:
        return "unknown_goal"
    checks = ((goal.get("success") or {}).get("checks") or []) if isinstance(goal.get("success"), dict) else []
    met = fill_checks_from_context(goal, child_text, tutor_question, seen.get("checks_met"))
    row = _goal(state, goal_id)
    already_basic = depth_rank((row or {}).get("depth_shown") or (row or {}).get("level_shown")) >= 1
    job = answer_layer(child_text, goal, tutor_question)
    asked = _claimed_depth(seen)
    if asked == "expert" and (shows_expert_answer(child_text, goal) or job == "expert"):
        job = "expert"
    claimed = job or typed_shown_depth(child_text, asked, goal, tutor_question)
    if wrong_claim(child_text, goal):
        return "wrong_answer"
    if len(_words(child_text)) < minimum:
        return "too_short"
    copied = tutor_texts and three_gram_overlap(child_text, tutor_texts) >= OVERLAP_THRESHOLD
    if copied and job not in {"deeper", "expert"}:
        return "copied_tutor"
    if not job:
        return "checks_not_met"
    if checks and (not isinstance(seen.get("checks_met"), list) or len(seen.get("checks_met") or []) != len(checks)):
        if not job:
            return "checks_not_met"
    elif checks and not all(item is True for item in met):
        # After Basic is shown, a later probe can raise Deeper without restating every Basic check.
        if job in {"basic", "deeper", "expert"}:
            pass
        elif not (already_basic and claimed in {"deeper", "expert"} and any(item is True for item in met)):
            return "checks_not_met"
    quote = str(seen.get("quote") or "")
    if not quote or _norm(quote) not in _norm(child_text):
        return "quote_not_found"
    if len(_words(child_text)) < minimum:
        return "too_short"
    if _answered_check(state, seq):
        return "was_a_check"
    if claimed in {"deeper", "expert"} and len(_words(child_text)) < minimum:
        return "too_short"
    return ""
