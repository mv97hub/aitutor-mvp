"""Reply checks the goals lesson uses when a child line or tutor reply is blank."""

from __future__ import annotations

SAY_THAT_AGAIN = "Say that again?"

_PROCEED_EXACT = {
    "good to proceed",
    "no questions",
    "no question",
    "next topic",
    "next",
    "got it",
    "ready",
    "move on",
    "move on anyway",
    "lets continue",
    "continue to next",
    "close",
    "close and move on",
    "done",
    "skip",
    "no final questions",
    "no final questions lets continue",
    "got it ready for the next topic",
}


def _proceed_text(answer: str) -> str:
    text = (answer or "").lower().replace("—", " ").replace("–", " ").replace("'", "")
    text = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in text)
    return " ".join(text.split())


_CONTINUE_QUESTION_MARKERS = (
    "ready for the next challenge",
    "move on to the next part",
    "move on to the next block",
    "move on to the next",
    "close and move on",
    "ready to move on",
    "want to move on",
    "like to move on",
    "or move on",
)


def tutor_asked_to_continue(text: str) -> bool:
    """The previous tutor turn asked the learner to continue or to move on."""
    if "?" not in (text or ""):
        return False
    lowered = (text or "").lower()
    return any(marker in lowered for marker in _CONTINUE_QUESTION_MARKERS)


def worked_continue_answer(answer: str) -> bool:
    """Yes, move on, or next part. A bare yes is only the word yes."""
    text = _proceed_text(answer)
    if not text:
        return False
    if text == "yes":
        return True
    words = text.split()
    if len(words) > 12:
        return False
    if any(token in words for token in ("not", "dont", "wrong", "confused")):
        return False
    return text in {"move on", "next part"} or "move on" in text or "next part" in text


def learner_ready_to_proceed(answer: str, flagged: bool) -> bool:
    """True when the learner wants the next topic or the block summary to finish."""
    if flagged:
        return True
    raw = answer or ""
    lowered = raw.lower()
    if "?" in raw or "elaborat" in lowered:
        return False
    text = _proceed_text(raw)
    if not text:
        return False
    if text in _PROCEED_EXACT:
        return True
    words = text.split()
    if len(words) > 14:
        return False
    if words[0] in {"what", "why", "how", "when", "where", "who", "can", "could", "would", "explain", "tell"}:
        return False
    if any(token in words for token in ("not", "wrong", "dont", "confused")):
        return False
    for phrase in (
        "good to proceed",
        "no questions",
        "no question",
        "no final questions",
        "next topic",
        "move on",
        "move on anyway",
        "lets continue",
        "continue to next",
        "close and move on",
        "next part",
        "got it ready for the next topic",
    ):
        if phrase in text:
            return True
    if text in {"ready", "next"} or text.endswith(" ready"):
        return True
    if "got it" in text:
        return True
    return False


_QUESTION_STARTS = {"what", "why", "how", "who", "can", "could", "would", "explain", "tell"}
_CLAUSE_STARTS = {"when", "where"}
_QUESTION_AUXILIARIES = {
    "did",
    "does",
    "do",
    "is",
    "are",
    "was",
    "were",
    "can",
    "could",
    "would",
    "should",
    "will",
    "has",
    "have",
    "had",
}


def _opens_as_question(words: list[str]) -> bool:
    """A question word. 'When the government borrows' is a clause, not a question."""
    if not words:
        return False
    if words[0] in _QUESTION_STARTS:
        return True
    return words[0] in _CLAUSE_STARTS and len(words) > 1 and words[1] in _QUESTION_AUXILIARIES


def learner_asks_question_or_background(answer: str) -> bool:
    """A question or a request for background, not an attempt at the goal."""
    raw = answer or ""
    if not raw.strip() or learner_ready_to_proceed(raw, False):
        return False
    lowered = raw.lower()
    if "?" in raw or "elaborat" in lowered:
        return True
    text = _proceed_text(raw)
    if not text:
        return False
    words = text.split()
    if _opens_as_question(words):
        return True
    return "background" in text or "more context" in text or "some context" in text


def reply_is_unreadable(reply: str) -> bool:
    """An empty reply, or one that is only dots, is not something the child can read.

    Empty text, whitespace, invisible characters, and a dots-only line are the
    same. The child hears the fixed line, and the try is not counted.
    """
    import unicodedata

    visible = [
        ch
        for ch in (reply or "")
        if not ch.isspace() and unicodedata.category(ch) not in {"Cf", "Cc"}
    ]
    text = "".join(visible)
    if not text:
        return True
    compact = text.replace(".", "").replace("…", "").replace("·", "").replace("。", "")
    return not compact
