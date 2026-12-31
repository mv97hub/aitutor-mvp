"""Bounded lesson conversation for the goals tutor."""

from __future__ import annotations

MAX_LINES = 16
MAX_LINE_CHARS = 800
MAX_TOTAL_CHARS = 6400
OMITTED_NOTE = "Earlier in this lesson, {count} lines were left out."


def _role(message: object) -> str:
    if isinstance(message, dict):
        return str(message.get("role") or "")
    return str(getattr(message, "role", "") or "")


def _content(message: object) -> str:
    if isinstance(message, dict):
        return str(message.get("content") or "")
    return str(getattr(message, "content", "") or "")


def _clip(text: str) -> str:
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) <= MAX_LINE_CHARS:
        return cleaned
    return cleaned[: MAX_LINE_CHARS - 1].rstrip() + "…"


def stored_lesson_lines(messages: list) -> list[dict[str, str]]:
    """Tutor and child lines from the stored chat, oldest first."""
    rows: list[dict[str, str]] = []
    for message in messages or []:
        role = _role(message)
        if role not in {"user", "assistant"}:
            continue
        content = _clip(_content(message))
        if not content:
            continue
        rows.append({"role": role, "content": content})
    return rows


def prior_lesson_messages(messages: list, current_child_line: str = "") -> list[dict[str, str]]:
    """Prior tutor and child lines. The current child line stays the latest user message."""
    rows = stored_lesson_lines(messages)
    current = " ".join(str(current_child_line or "").split())
    if current and rows and rows[-1]["role"] == "user" and rows[-1]["content"] == _clip(current):
        rows = rows[:-1]
    return bound_lesson_messages(rows)


def bound_lesson_messages(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Keep the latest lesson lines inside a fixed line and character budget."""
    kept: list[dict[str, str]] = []
    total = 0
    for row in reversed(rows):
        content = row.get("content") or ""
        if kept and (len(kept) >= MAX_LINES or total + len(content) > MAX_TOTAL_CHARS):
            break
        kept.append({"role": row["role"], "content": content})
        total += len(content)
    kept.reverse()
    omitted = len(rows) - len(kept)
    if omitted > 0:
        return [{"role": "user", "content": OMITTED_NOTE.format(count=omitted)}, *kept]
    return kept


def transcript_prompt_lines(messages: list, current_child_line: str = "") -> list[str]:
    """Plain lines for the dynamic prompt section."""
    prior = prior_lesson_messages(messages, current_child_line)
    if not prior:
        return ["No earlier lesson lines yet."]
    lines = ["Lesson conversation so far. Use these earlier tutor and child lines. Score only the latest child line."]
    for row in prior:
        speaker = "Tutor" if row["role"] == "assistant" else "Child"
        lines.append(f"{speaker}: {row['content']}")
    return lines
