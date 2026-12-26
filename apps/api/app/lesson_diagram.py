"""Check a goals-lesson diagram before it is stored or drawn.

The model describes a small picture. The app draws it. A bad figure is dropped
and the text reply stays. The model never returns an image file, an image URL,
SVG, HTML, or a free-form drawing prompt.
"""

from __future__ import annotations

import math
import re

NAMED_KINDS = frozenset({"boxes", "compare", "timeline", "bars", "ppc", "market", "adas"})
_BOX_KEYS = frozenset({"kind", "layout", "labels"})
_COMPARE_KEYS = frozenset({"kind", "left_title", "right_title", "rows"})
_ROW_KEYS = frozenset({"left", "right"})
_TIMELINE_KEYS = frozenset({"kind", "events"})
_EVENT_KEYS = frozenset({"when", "label"})
_BARS_KEYS = frozenset({"kind", "bars"})
_BAR_KEYS = frozenset({"label", "value"})
_PPC_KEYS = frozenset({"kind", "x_label", "y_label", "shape", "points"})
_PPC_POINT_KEYS = frozenset({"label", "role"})
_MARKET_KEYS = frozenset({"kind", "x_label", "y_label", "supply", "demand"})
_ADAS_KEYS = frozenset({"kind", "x_label", "y_label"})
_LAYOUTS = frozenset({"row", "cycle"})
_PPC_SHAPES = frozenset({"bowed", "straight"})
_PPC_ROLES = frozenset({"on", "inside", "outside"})
_PPC_SHIFTS = frozenset({"out", "in", "none"})
_MARKET_SHIFTS = frozenset({"none", "supply_left", "supply_right", "demand_left", "demand_right"})
_ADAS_SHIFTS = frozenset({"none", "ad_left", "ad_right", "sras_left", "sras_right", "lras_left", "lras_right"})
_MAX_LABEL = 32
_MAX_BAR = 100
_MAX_BAR_RATIO = 20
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


def _keys_ok(diagram: dict, required: frozenset[str], optional: frozenset[str] = frozenset()) -> bool:
    keys = set(diagram)
    if not required <= keys:
        return False
    return not (keys - required - optional)


def _shift(value: object, allowed: frozenset[str]) -> str | None:
    if value is None:
        return "none"
    if not isinstance(value, str) or value not in allowed:
        return None
    return value


def _bar_value(value: object) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0 or number > _MAX_BAR:
        return None
    if number.is_integer():
        return int(number)
    return number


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


def _timeline(diagram: dict) -> dict | None:
    if set(diagram) != _TIMELINE_KEYS:
        return None
    raw = diagram.get("events")
    if not isinstance(raw, list) or not 3 <= len(raw) <= 6:
        return None
    events: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict) or set(item) != _EVENT_KEYS:
            return None
        when = _label(item.get("when"))
        label = _label(item.get("label"))
        if when is None or label is None:
            return None
        events.append({"when": when, "label": label})
    return {"kind": "timeline", "events": events}


def _bars(diagram: dict) -> dict | None:
    if set(diagram) != _BARS_KEYS:
        return None
    raw = diagram.get("bars")
    if not isinstance(raw, list) or not 2 <= len(raw) <= 5:
        return None
    bars: list[dict[str, object]] = []
    values: list[float] = []
    for item in raw:
        if not isinstance(item, dict) or set(item) != _BAR_KEYS:
            return None
        label = _label(item.get("label"))
        value = _bar_value(item.get("value"))
        if label is None or value is None:
            return None
        bars.append({"label": label, "value": value})
        values.append(float(value))
    positives = [value for value in values if value > 0]
    if positives and max(positives) / min(positives) > _MAX_BAR_RATIO:
        return None
    return {"kind": "bars", "bars": bars}


def _ppc(diagram: dict) -> dict | None:
    if not _keys_ok(diagram, _PPC_KEYS, frozenset({"shift"})):
        return None
    x_label = _label(diagram.get("x_label"))
    y_label = _label(diagram.get("y_label"))
    shape = diagram.get("shape")
    shift = _shift(diagram.get("shift"), _PPC_SHIFTS)
    raw = diagram.get("points")
    if x_label is None or y_label is None or shape not in _PPC_SHAPES or shift is None:
        return None
    if not isinstance(raw, list) or not 2 <= len(raw) <= 4:
        return None
    points: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict) or set(item) != _PPC_POINT_KEYS:
            return None
        label = _label(item.get("label"))
        role = item.get("role")
        if label is None or role not in _PPC_ROLES:
            return None
        points.append({"label": label, "role": str(role)})
    return {
        "kind": "ppc",
        "x_label": x_label,
        "y_label": y_label,
        "shape": shape,
        "points": points,
        "shift": shift,
    }


def _market(diagram: dict) -> dict | None:
    if not _keys_ok(diagram, _MARKET_KEYS, frozenset({"shift"})):
        return None
    x_label = _label(diagram.get("x_label"))
    y_label = _label(diagram.get("y_label"))
    shift = _shift(diagram.get("shift"), _MARKET_SHIFTS)
    if x_label is None or y_label is None or shift is None:
        return None
    if diagram.get("supply") != "up" or diagram.get("demand") != "down":
        return None
    return {
        "kind": "market",
        "x_label": x_label,
        "y_label": y_label,
        "supply": "up",
        "demand": "down",
        "shift": shift,
    }


def _adas(diagram: dict) -> dict | None:
    if not _keys_ok(diagram, _ADAS_KEYS, frozenset({"shift"})):
        return None
    x_label = _label(diagram.get("x_label"))
    y_label = _label(diagram.get("y_label"))
    shift = _shift(diagram.get("shift"), _ADAS_SHIFTS)
    if x_label is None or y_label is None or shift is None:
        return None
    return {
        "kind": "adas",
        "x_label": x_label,
        "y_label": y_label,
        "shift": shift,
    }


def check_lesson_diagram(diagram: object) -> dict | None:
    """Return a cleaned named spec, or None when the figure must be dropped.

    A tutor map request is not a named spec. Maps stay off this path.
    """
    if diagram is None:
        return None
    if not isinstance(diagram, dict):
        return None
    kind = diagram.get("kind")
    if kind == "boxes":
        return _boxes(diagram)
    if kind == "compare":
        return _compare(diagram)
    if kind == "timeline":
        return _timeline(diagram)
    if kind == "bars":
        return _bars(diagram)
    if kind == "ppc":
        return _ppc(diagram)
    if kind == "market":
        return _market(diagram)
    if kind == "adas":
        return _adas(diagram)
    return None


def diagram_texts(diagram: dict) -> list[str]:
    kind = diagram.get("kind")
    if kind == "boxes":
        return [str(label) for label in diagram.get("labels") or []]
    if kind == "compare":
        texts = [str(diagram.get("left_title") or ""), str(diagram.get("right_title") or "")]
        for row in diagram.get("rows") or []:
            if isinstance(row, dict):
                texts.append(str(row.get("left") or ""))
                texts.append(str(row.get("right") or ""))
        return texts
    if kind == "timeline":
        texts: list[str] = []
        for event in diagram.get("events") or []:
            if isinstance(event, dict):
                texts.append(str(event.get("when") or ""))
                texts.append(str(event.get("label") or ""))
        return texts
    if kind == "bars":
        texts = []
        for bar in diagram.get("bars") or []:
            if isinstance(bar, dict):
                texts.append(str(bar.get("label") or ""))
                texts.append(str(bar.get("value") if bar.get("value") is not None else ""))
        return texts
    if kind == "ppc":
        texts = [str(diagram.get("x_label") or ""), str(diagram.get("y_label") or "")]
        for point in diagram.get("points") or []:
            if isinstance(point, dict):
                texts.append(str(point.get("label") or ""))
        return texts
    if kind in {"market", "adas"}:
        return [str(diagram.get("x_label") or ""), str(diagram.get("y_label") or "")]
    if kind == "map":
        texts = [str(diagram.get("title") or ""), str(diagram.get("caption") or "")]
        for place in diagram.get("places") or []:
            if isinstance(place, dict):
                texts.append(str(place.get("label") or ""))
        for route in diagram.get("routes") or []:
            if isinstance(route, dict):
                texts.append(str(route.get("label") or ""))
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
    frozen_maps: object = None,
) -> dict | None:
    checked = check_lesson_diagram(diagram)
    if checked is None and isinstance(diagram, dict) and diagram.get("kind") == "map":
        from app.course_maps import resolve_tutor_map

        checked = resolve_tutor_map(diagram, frozen_maps)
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
    checked = check_lesson_diagram(raw)
    if checked is not None:
        return checked
    from app.course_maps import check_stored_map

    return check_stored_map(raw)
