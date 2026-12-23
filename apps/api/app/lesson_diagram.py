"""Check a goals-lesson diagram before it is stored or drawn.

The model describes a small picture. The app draws it. A bad figure is dropped
and the text reply stays. The model never returns an image file, an image URL,
SVG, HTML, or a free-form drawing prompt.
"""

from __future__ import annotations

import re

NAMED_KINDS = frozenset({"boxes", "compare"})
_BOX_KEYS = frozenset({"kind", "layout", "labels"})
_COMPARE_KEYS = frozenset({"kind", "left_title", "right_title", "rows"})
_ROW_KEYS = frozenset({"left", "right"})
_LAYOUTS = frozenset({"row", "cycle"})
_MAX_LABEL = 32
_MARKUP = re.compile(r"[<>&]|://|www\.|javascript:", re.IGNORECASE)
_QUIZ_MOVES = frozenset({"mcq", "retrieval_check"})


def _label(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if not text or len(text) > _MAX_LABEL:
        return None
    if any(ord(char) < 32 for char in text):
        return None
    if _MARKUP.search(text):
        return None
    return text


def _boxes(diagram: dict) -> dict | None:
    if set(diagram) != _BOX_KEYS:
        return None
    layout = diagram.get("layout")
    if layout not in _LAYOUTS:
        return None
    raw = diagram.get("labels")
    if not isinstance(raw, list) or not 2 <= len(raw) <= 5:
        return None
    labels: list[str] = []
    for item in raw:
        label = _label(item)
        if label is None:
            return None
        labels.append(label)
    return {"kind": "boxes", "layout": layout, "labels": labels}


def _compare(diagram: dict) -> dict | None:
    if set(diagram) != _COMPARE_KEYS:
        return None
    left_title = _label(diagram.get("left_title"))
    right_title = _label(diagram.get("right_title"))
    raw = diagram.get("rows")
    if left_title is None or right_title is None:
        return None
    if not isinstance(raw, list) or not 2 <= len(raw) <= 3:
        return None
    rows: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict) or set(item) != _ROW_KEYS:
            return None
        left = _label(item.get("left"))
        right = _label(item.get("right"))
        if left is None or right is None:
            return None
        rows.append({"left": left, "right": right})
    return {
        "kind": "compare",
        "left_title": left_title,
        "right_title": right_title,
        "rows": rows,
    }


def check_lesson_diagram(diagram: object) -> dict | None:
    """Return a cleaned boxes or compare spec, or None when the figure must be dropped."""
    if diagram is None:
        return None
    if not isinstance(diagram, dict):
        return None
    kind = diagram.get("kind")
    if kind == "boxes":
        return _boxes(diagram)
    if kind == "compare":
        return _compare(diagram)
    return None


def diagram_texts(diagram: dict) -> list[str]:
    if diagram.get("kind") == "boxes":
        return [str(label) for label in diagram.get("labels") or []]
    if diagram.get("kind") == "compare":
        texts = [str(diagram.get("left_title") or ""), str(diagram.get("right_title") or "")]
        for row in diagram.get("rows") or []:
            if isinstance(row, dict):
                texts.append(str(row.get("left") or ""))
                texts.append(str(row.get("right") or ""))
        return texts
    return []


def quiz_blocks_diagram(
    *,
    intent: str = "",
    move: str = "",
    open_check_id: object = None,
    attaching_check: bool = False,
) -> bool:
    """A quiz turn, or an open check, must not carry a figure."""
    if str(intent or "") == "check":
        return True
    if str(move or "") in _QUIZ_MOVES:
        return True
    if open_check_id:
        return True
    return bool(attaching_check)


def diagram_gives_answer(diagram: dict, answer: str) -> bool:
    needle = " ".join(str(answer or "").split()).casefold()
    if len(needle) < 3:
        return False
    return any(needle in " ".join(text.split()).casefold() for text in diagram_texts(diagram))


def kept_lesson_diagram(
    diagram: object,
    *,
    intent: str = "",
    move: str = "",
    open_check_id: object = None,
    attaching_check: bool = False,
    answer: str = "",
) -> dict | None:
    checked = check_lesson_diagram(diagram)
    if checked is None:
        return None
    if quiz_blocks_diagram(
        intent=intent,
        move=move,
        open_check_id=open_check_id,
        attaching_check=attaching_check,
    ):
        return None
    if answer and diagram_gives_answer(checked, answer):
        return None
    return checked


def stored_lesson_diagram(raw: object) -> dict | None:
    """Re-check a stored spec on read. A later checker change can hide an old figure."""
    return check_lesson_diagram(raw)
