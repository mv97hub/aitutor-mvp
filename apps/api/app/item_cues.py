"""Child-turn cues for a goals lesson: stuck nudges, a bare yes, and start-over."""

from __future__ import annotations

import re

_SPACE = re.compile(r"\s+")
_BARE_YES = re.compile(
    r"^(?:yes|yeah|yep|yup|ok|okay|sure|k|ready)(?:\s+(?:please|thanks|thank you))?$",
    re.I,
)
_IDK = re.compile(
    r"^(?:idk|i don't know|i dont know|dunno|no idea|not sure)(?:\s+(?:please|thanks|thank you))?$",
    re.I,
)
_START_OVER = re.compile(
    r"\b(?:start over|start again|begin again|from the beginning|restart(?: the lesson)?)\b",
    re.I,
)
_STUCK_NUDGES = {
    "what's next",
    "whats next",
    "what should we do next",
}
_QUESTION = re.compile(r"\?")


def _norm(text: object) -> str:
    return _SPACE.sub(" ", str(text or "")).strip()


def _fold(text: object) -> str:
    return _norm(text).casefold().rstrip("?.! ")


def is_stuck_nudge(text: object) -> bool:
    return _fold(text) in _STUCK_NUDGES


def is_bare_yes(text: object) -> bool:
    """True for a bare yes, idk, or a one-word reply."""
    folded = _fold(text)
    if not folded:
        return False
    if _BARE_YES.match(folded) or _IDK.match(folded):
        return True
    if is_stuck_nudge(folded) or is_start_over(folded):
        return False
    return len(folded.split()) == 1


def is_start_over(text: object) -> bool:
    return bool(_START_OVER.search(_norm(text)))


_HINT_REQUEST = re.compile(
    r"\b(?:hint|clue)\b|\b(?:give me|can you give|could you give|need)\b.{0,24}\b(?:hint|help|clue)\b",
    re.I,
)


def is_hint_request(text: object) -> bool:
    """True when the student asked for a hint rather than answering."""
    raw = _norm(text)
    if not raw:
        return False
    return bool(_HINT_REQUEST.search(raw))


def is_side_question(text: object) -> bool:
    """A question or aside that is not the student's lesson sentence."""
    from app.item_reply import _opens_as_question, _proceed_text, learner_asks_question_or_background

    raw = _norm(text)
    if not raw or is_hint_request(raw) or is_stuck_nudge(raw) or is_start_over(raw):
        return False
    if not learner_asks_question_or_background(raw):
        return False
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", raw) if part.strip()]
    for sentence in sentences:
        if sentence.endswith("?"):
            continue
        words = _proceed_text(sentence).split()
        if _opens_as_question(words):
            continue
        if len(sentence.split()) >= 6:
            return False
    return True


def student_sentence_readable(text: object) -> bool:
    """True when the student already wrote a line the tutor can read."""
    from app.item_reply import reply_is_unreadable

    raw = _norm(text)
    if not raw or reply_is_unreadable(raw):
        return False
    return True


def tutor_asked_question(text: object) -> bool:
    return bool(_QUESTION.search(str(text or "")))


def last_tutor_question(text: object) -> str:
    raw = _norm(text)
    if not raw:
        return ""
    parts = [part.strip() for part in re.split(r"(?<=[?])\s+", raw) if part.strip()]
    questions = [part for part in parts if part.endswith("?")]
    if questions:
        return questions[-1]
    sentences = [part.strip() for part in re.split(r"(?<=[.!])\s+", raw) if part.strip()]
    return sentences[-1] if sentences else raw


def shorter_question(text: object) -> str:
    question = last_tutor_question(text)
    words = question.split()
    if len(words) <= 14:
        return question if question.endswith("?") else f"{question}?"
    clipped = " ".join(words[:14]).rstrip(".,;:")
    return clipped if clipped.endswith("?") else f"{clipped}?"


def _message_parts(message: object) -> tuple[str, str, int]:
    if isinstance(message, dict):
        return str(message.get("role") or ""), str(message.get("content") or ""), int(message.get("seq") or 0)
    return (
        str(getattr(message, "role", "") or ""),
        str(getattr(message, "content", "") or ""),
        int(getattr(message, "seq", 0) or 0),
    )


def _check_answer_seqs(state: dict) -> set[int]:
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    return {
        int(check.get("answered_seq") or 0)
        for check in checks.values()
        if isinstance(check, dict) and check.get("answered_seq")
    }


def _stated_goal_id(spec: dict, text: object, tutor_question: object = "") -> str:
    """The goal a typed sentence is about, or empty."""
    from app.item_score import _goal_topic_tokens, _on_topic, _token_set, is_non_answer, wrong_claim

    if is_non_answer(text) or not _norm(text):
        return ""
    child = _token_set(text)
    best_id = ""
    best_shared = 0
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    for item in rows or []:
        if not isinstance(item, dict) or wrong_claim(text, item):
            continue
        if not _on_topic(text, item, tutor_question):
            continue
        shared = len(child & _goal_topic_tokens(item))
        goal_id = str(item.get("id") or "")
        if goal_id and shared > best_shared:
            best_shared = shared
            best_id = goal_id
    return best_id


def student_already_said_idea(goal: dict, spec: dict, state: dict, messages: list | None) -> bool:
    """True when a typed sentence already named this goal's idea."""
    goal_id = str((goal or {}).get("id") or "")
    if not goal_id or not messages:
        return False
    check_seqs = _check_answer_seqs(state)
    prior_tutor = ""
    for message in messages:
        role, content, seq = _message_parts(message)
        if role == "assistant" and content.strip():
            prior_tutor = content
            continue
        if role != "user" or not content.strip():
            continue
        if seq and seq in check_seqs:
            continue
        if is_hint_request(content) or is_side_question(content):
            continue
        if _stated_goal_id(spec, content, prior_tutor) == goal_id:
            return True
        label = _fold(goal.get("text") or goal.get("child_text") or "")
        accepted = _fold(prior_tutor)
        if label and label in accepted and any(
            marker in accepted
            for marker in ("went deeper", "made a start", "hit the goal", "you can stop", "whole map story")
        ):
            return True
    last_ids = [str(item) for item in (state.get("last_item_ids") or [])]
    if goal_id in last_ids and _last_accepted_student_sentence(messages):
        return True
    return False


def _last_accepted_student_sentence(messages: list | None) -> str:
    last_user = ""
    last_tutor_after = ""
    for message in messages or []:
        role, content, _seq = _message_parts(message)
        if role == "user" and content.strip():
            if is_stuck_nudge(content) or is_hint_request(content) or is_side_question(content):
                continue
            if _fold(content).startswith(("quiz me", "test me")):
                continue
            last_user = content
            last_tutor_after = ""
            continue
        if role == "assistant" and last_user and content.strip():
            last_tutor_after = content
    if not last_user or not last_tutor_after:
        return ""
    folded = last_tutor_after.casefold()
    if any(marker in folded for marker in ("say that again", "not quite", "try again", "that is not")):
        return ""
    return last_user


def _unfinished_row(item: dict, shown: int) -> dict:
    return {
        "id": str(item.get("id") or ""),
        "label": str(item.get("text") or item.get("child_text") or "this outcome"),
        "child_text": str(item.get("child_text") or item.get("text") or "this outcome"),
        "shown": shown,
        "missing": missing_piece_hint(shown, item),
        "goal": item,
    }


def unmet_finish_goal(state: dict, spec: dict) -> dict | None:
    """The first must-have outcome still below the lesson finish depth."""
    from app.item_spec import depth_rank, finish_depth_of, tutor_spec

    spec = tutor_spec(spec) if spec else {"outcomes": []}
    finish = depth_rank(finish_depth_of(spec)) or 1
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    for item in rows or []:
        if not isinstance(item, dict) or str(item.get("priority") or "core") == "stretch":
            continue
        goal_id = str(item.get("id") or "")
        row = goals.get(goal_id) if isinstance(goals.get(goal_id), dict) else {}
        shown = depth_rank(row.get("depth_shown") or row.get("level_shown"))
        if shown < finish:
            return _unfinished_row(item, shown)
    return None


def unfinished_goal_for_nudge(state: dict, spec: dict, messages: list | None = None) -> dict | None:
    """What's next names the next open goal, skipping an idea the student already said."""
    from app.item_spec import depth_rank, finish_depth_of, tutor_spec

    spec = tutor_spec(spec) if spec else {"outcomes": []}
    finish = depth_rank(finish_depth_of(spec)) or 1
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    held: dict | None = None
    for item in rows or []:
        if not isinstance(item, dict) or str(item.get("priority") or "core") == "stretch":
            continue
        goal_id = str(item.get("id") or "")
        row = goals.get(goal_id) if isinstance(goals.get(goal_id), dict) else {}
        shown = depth_rank(row.get("depth_shown") or row.get("level_shown"))
        if shown >= finish:
            continue
        current = _unfinished_row(item, shown)
        if held is None:
            held = current
        if student_already_said_idea(item, spec, state, messages):
            continue
        return current
    if held is not None and student_already_said_idea(held.get("goal") or {}, spec, state, messages):
        return None
    return held


def _goal_task(goal: dict | None) -> str:
    body = goal if isinstance(goal, dict) else {}
    return _fold(body.get("text") or body.get("child_text") or body.get("label") or "")


def _plain(text: object) -> str:
    return _norm(text).rstrip(".!?")


def _ordinary_hint(shown: int, goal: dict | None) -> str:
    if shown <= 0:
        return "what this goal is asking, in your own words"
    if shown == 1:
        return "saying that idea in your own words"
    return "the limit of this idea"


def ordinary_goal_name(unfinished: dict) -> str:
    """A short ordinary name for the next unfinished goal, not the curriculum sentence."""
    raw = _plain(unfinished.get("child_text") or unfinished.get("label") or "")
    raw = re.sub(
        r"^(?:explain|identify|use|compare|calculate|predict|describe|sequence)\s+(?:how|what|why|the)?\s*",
        "",
        raw,
        flags=re.I,
    ).strip()
    words = raw.split()
    if len(words) > 12:
        raw = " ".join(words[:12])
    return raw.rstrip(".!?")


def _ordinary_question(unfinished: dict, shown: int, goal: dict | None) -> str:
    del unfinished, goal
    if shown <= 0:
        return "What is the main idea here?"
    if shown == 1:
        return "Why does that happen, or how would you use it?"
    return "When would that stop working?"


def missing_piece_hint(shown: int, goal: dict | None = None) -> str:
    """Name the gap still open, without stating the answer."""
    task = _goal_task(goal)
    if "sequence" in task or "marathon" in task:
        if shown <= 0:
            return "the order of the four battles"
        return "the dates, or which invasion Marathon belongs to"
    if "main question or claim" in task:
        if shown <= 0:
            return "what the passage is mainly asking or saying"
        return "the central question or claim, apart from the examples"
    if "reasons to support" in task:
        if shown <= 0:
            return "which reasons go with the main idea"
        return "how those reasons support the conclusion"
    if "report about the past" in task:
        if shown <= 0:
            return "the difference between the story and what backs it up"
        return "the source or evidence that supports the report"
    if "careful questions" in task:
        if shown <= 0:
            return "how a question can help someone think more carefully"
        return "how a question can show an unclear meaning or a weak reason"
    if "evidence" in task and ("battle" in task or "polis" in task or "persian" in task):
        return "which battle you would use, and what more than one polis did there"
    if "inflation rate" in task and "calculate" in task:
        return "the percent change from the earlier index"
    if "price index" in task:
        return "what the index tells you, and what the rate tells you"
    if "purchasing power" in task or "nominal income" in task:
        return "how pay changed compared with prices"
    return _ordinary_hint(shown, goal)


def stuck_nudge_question(unfinished: dict) -> str:
    shown = int(unfinished.get("shown") or 0)
    goal = unfinished.get("goal") if isinstance(unfinished.get("goal"), dict) else unfinished
    task = _goal_task(goal) or _fold(unfinished.get("child_text") or unfinished.get("label") or "this goal")
    if "sequence" in task or "marathon" in task:
        if shown <= 0:
            return "In what order did Marathon, Thermopylae, Salamis, and Plataea happen?"
        return "What year was Marathon, and which invasion does Marathon belong to?"
    if "main question or claim" in task:
        if shown <= 0:
            return "In one sentence, what is the passage mainly asking or saying?"
        return "In one sentence, what is the central question or claim, apart from the examples?"
    if "reasons to support" in task:
        if shown <= 0:
            return "In one sentence, which reasons go with the main idea?"
        return "In one sentence, how do those reasons support the conclusion?"
    if "report about the past" in task:
        if shown <= 0:
            return "In one sentence, what is the story about the past, and what backs it up?"
        return "In one sentence, what source or evidence supports that report?"
    if "careful questions" in task:
        if shown <= 0:
            return "In one sentence, how can a question help someone think more carefully?"
        return "In one sentence, how can a question show an unclear meaning or a weak reason?"
    if "evidence" in task and ("battle" in task or "polis" in task or "persian" in task):
        return "Which battle would you use, and what did more than one polis do together there?"
    if "inflation rate" in task and "calculate" in task:
        return "If the index goes from 120 to 126, how do you find the inflation rate?"
    if "price index" in task:
        return "What does the index tell you, and what does the inflation rate tell you?"
    if "purchasing power" in task or "nominal income" in task:
        return "If pay rises 3% and prices rise 5%, what happens to purchasing power?"
    if "gdp" in task and "calculate" in task:
        return "How do you calculate GDP from consumption, investment, government spending, and net exports?"
    return _ordinary_question(unfinished, shown, goal if isinstance(goal, dict) else None)


def stuck_nudge_reply(unfinished: dict) -> str:
    """Name the next unfinished goal in ordinary words and ask one question. Do not paste the goal text."""
    question = stuck_nudge_question(unfinished)
    name = ordinary_goal_name(unfinished)
    if name and name.casefold() not in question.casefold():
        return f"{name}. {question}"
    return question


def close_lesson_line() -> str:
    return "You can stop here. The ideas for this topic are already on the page."


def _last_question_sentence(text: object) -> str:
    raw = _SPACE.sub(" ", str(text or "")).strip()
    parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+", raw) if part.strip()]
    questions = [part for part in parts if part.endswith("?")]
    return questions[-1] if questions else ""


def quiz_follow_up_line(goal: dict | None, prior_tutor: object = "") -> str:
    """After a correct Basic pick, Quiz me asks the same follow-up question in words."""
    question = _last_question_sentence(prior_tutor)
    if question and "could not open that check" not in question.casefold():
        return question if question.endswith("?") else f"{question}?"
    shown = 1
    unfinished = {
        "shown": shown,
        "label": str((goal or {}).get("text") or "this idea"),
        "child_text": str((goal or {}).get("child_text") or (goal or {}).get("text") or "this idea"),
        "goal": goal or {},
    }
    return stuck_nudge_question(unfinished)


def missing_piece_line(goal: dict | None, child_text: object = "") -> str:
    body = goal if isinstance(goal, dict) else {}
    success = body.get("success") if isinstance(body.get("success"), dict) else {}
    line = str(success.get("line") or body.get("deeper") or body.get("basic") or "").strip()
    if line:
        return line
    return "the missing piece of this outcome"
