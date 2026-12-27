"""Checked course maps. The app owns the outline. The author places labels and routes.

A lesson turn never invents a coastline, a place, or a route. The tutor names a
stored map and which of its places or routes to highlight. The app draws that
stored map.
"""

from __future__ import annotations

import re

OUTLINES = (
    "aegean",
    "europe-1914",
    "britain-india",
    "ww2-theaters",
    "pacific",
    "mediterranean",
    "western-europe",
)
OUTLINE_SET = frozenset(OUTLINES)
_CROP_ID = re.compile(r"^crop-[a-z0-9-]{1,26}$")
_MAP_KEYS = frozenset({"id", "title", "outline", "places", "routes", "caption"})
_PLACE_KEYS = frozenset({"id", "label", "x", "y"})
_ROUTE_KEYS = frozenset({"id", "label", "place_ids"})
_ID = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
_MAX_TITLE = 48
_MAX_LABEL = 32
_MAX_CAPTION = 120
_MARKUP = re.compile(r"[<>&]|://|www\.|javascript:", re.IGNORECASE)
_FIGURATIVE = re.compile(
    r"\b(?:poor map of|starting map|role is a starting map|membership is a poor map)\b",
    re.IGNORECASE,
)
_ASKS_MAP = re.compile(
    r"\b(?:on a map|use a(?: pre-1914)? map|worked map|map and timeline|map or short source|"
    r"regions on a map|political labels|trace .{0,40} map|map example)\b",
    re.IGNORECASE,
)
_SPACE = re.compile(r"\s+")


def _trim(value: object) -> str:
    return _SPACE.sub(" ", str(value or "")).strip()


def _plain(value: object, limit: int) -> str | None:
    text = _trim(value)
    if not text or len(text) > limit:
        return None
    if any(ord(char) < 32 for char in text):
        return None
    if _MARKUP.search(text):
        return None
    return text


def _ident(value: object) -> str | None:
    text = _trim(value).lower()
    if not _ID.match(text):
        return None
    return text


def _coord(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if number < 0 or number > 100:
        return None
    if number.is_integer():
        return int(number)
    return round(number, 2)


def outline_allowed(outline: object, extra: set[str] | None = None) -> bool:
    text = _trim(outline)
    if text in OUTLINE_SET:
        return True
    if extra is not None:
        return text in extra
    return bool(_CROP_ID.match(text))


def check_course_map(raw: object, extra_outlines: set[str] | None = None) -> dict | None:
    """Return one cleaned stored map, or None when it must be dropped."""
    if not isinstance(raw, dict) or set(raw) != _MAP_KEYS:
        return None
    map_id = _ident(raw.get("id"))
    title = _plain(raw.get("title"), _MAX_TITLE)
    outline = _trim(raw.get("outline"))
    caption = _plain(raw.get("caption"), _MAX_CAPTION)
    if map_id is None or title is None or caption is None or not outline_allowed(outline, extra_outlines):
        return None
    places_raw = raw.get("places")
    if not isinstance(places_raw, list) or not 2 <= len(places_raw) <= 8:
        return None
    places: list[dict] = []
    place_ids: set[str] = set()
    for item in places_raw:
        if not isinstance(item, dict) or set(item) != _PLACE_KEYS:
            return None
        place_id = _ident(item.get("id"))
        label = _plain(item.get("label"), _MAX_LABEL)
        x = _coord(item.get("x"))
        y = _coord(item.get("y"))
        if place_id is None or label is None or x is None or y is None or place_id in place_ids:
            return None
        place_ids.add(place_id)
        places.append({"id": place_id, "label": label, "x": x, "y": y})
    routes_raw = raw.get("routes")
    if not isinstance(routes_raw, list) or len(routes_raw) > 4:
        return None
    routes: list[dict] = []
    route_ids: set[str] = set()
    for item in routes_raw:
        if not isinstance(item, dict) or set(item) != _ROUTE_KEYS:
            return None
        route_id = _ident(item.get("id"))
        label = _plain(item.get("label"), _MAX_LABEL)
        hops = item.get("place_ids")
        if route_id is None or label is None or route_id in route_ids or route_id in place_ids:
            return None
        if not isinstance(hops, list) or not 2 <= len(hops) <= 8:
            return None
        cleaned_hops: list[str] = []
        for hop in hops:
            hop_id = _ident(hop)
            if hop_id is None or hop_id not in place_ids:
                return None
            cleaned_hops.append(hop_id)
        route_ids.add(route_id)
        routes.append({"id": route_id, "label": label, "place_ids": cleaned_hops})
    return {
        "id": map_id,
        "title": title,
        "outline": outline,
        "places": places,
        "routes": routes,
        "caption": caption,
    }


def check_course_maps(raw: object, extra_outlines: set[str] | None = None) -> list[dict]:
    """Keep only maps that pass the checker. Duplicate ids keep the first."""
    if not isinstance(raw, list):
        return []
    kept: list[dict] = []
    seen: set[str] = set()
    for item in raw:
        checked = check_course_map(item, extra_outlines)
        if checked is None or checked["id"] in seen:
            continue
        seen.add(checked["id"])
        kept.append(checked)
    return kept


def map_catalog_problems(raw: object, extra_outlines: set[str] | None = None) -> list[str]:
    if raw in (None, []):
        return []
    if not isinstance(raw, list):
        return ["The course maps must be a list."]
    problems: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(raw, start=1):
        checked = check_course_map(item, extra_outlines)
        if checked is None:
            problems.append(f"Map {index} does not pass the map checker.")
            continue
        if checked["id"] in seen:
            problems.append(f"Map id {checked['id']} is used twice.")
        seen.add(checked["id"])
    return problems


def known_map_ids(maps: object) -> set[str]:
    return {item["id"] for item in check_course_maps(maps)}


def clean_map_ids(raw: object, known: set[str] | None = None) -> list[str]:
    if not isinstance(raw, list):
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw:
        map_id = _ident(item)
        if map_id is None or map_id in seen:
            continue
        if known is not None and map_id not in known:
            continue
        seen.add(map_id)
        cleaned.append(map_id)
    return cleaned


def maps_by_id(maps: object) -> dict[str, dict]:
    return {item["id"]: item for item in check_course_maps(maps)}


def freeze_lesson_maps(course_maps: object, map_ids: object) -> list[dict]:
    """The stored maps this lesson named, copied at open."""
    catalog = maps_by_id(course_maps)
    frozen: list[dict] = []
    for map_id in clean_map_ids(map_ids, set(catalog)):
        frozen.append(dict(catalog[map_id]))
    return frozen


def _lesson_texts(node: object, spec: object) -> list[str]:
    texts: list[str] = []
    if isinstance(node, dict):
        texts.append(_trim(node.get("title")))
        texts.append(_trim(node.get("description")))
    else:
        texts.append(_trim(getattr(node, "title", "")))
        texts.append(_trim(getattr(node, "description", "")))
    body = spec if isinstance(spec, dict) else {}
    texts.append(_trim(body.get("big_question")))
    for item in body.get("key_items") or []:
        if isinstance(item, dict):
            texts.append(_trim(item.get("text")))
            texts.extend(_trim(item.get(field)) for field in ("basic", "deeper", "expert"))
        else:
            texts.append(_trim(item))
    for outcome in body.get("outcomes") or body.get("items") or []:
        if not isinstance(outcome, dict):
            texts.append(_trim(outcome))
            continue
        texts.append(_trim(outcome.get("text") or outcome.get("statement") or outcome.get("child_text")))
        texts.extend(_trim(outcome.get(field)) for field in ("basic", "deeper", "expert"))
        success = outcome.get("success") if isinstance(outcome.get("success"), dict) else {}
        texts.append(_trim(success.get("line")))
        for check in success.get("checks") or []:
            texts.append(_trim(check))
    return [text for text in texts if text]


def lesson_asks_for_map(node: object, spec: object = None) -> bool:
    """True when the lesson asks the child to use a geographic map."""
    body = spec if isinstance(spec, dict) else (
        node.get("learning_spec") if isinstance(node, dict) else getattr(node, "learning_spec", None)
    )
    blob = " ".join(_lesson_texts(node, body if isinstance(body, dict) else {}))
    if not blob:
        return False
    stripped = _FIGURATIVE.sub(" ", blob)
    if _ASKS_MAP.search(stripped):
        return True
    return bool(re.search(r"\bmaps?\b", stripped, re.IGNORECASE) and re.search(
        r"\b(?:trace|locate|label|route|region|border|theater|theatre|campaign|empire|colony)\b",
        stripped,
        re.IGNORECASE,
    ))


def lesson_map_problems(node: object, spec: object, course_maps: object) -> list[str]:
    catalog = maps_by_id(course_maps)
    body = spec if isinstance(spec, dict) else {}
    named = clean_map_ids(body.get("map_ids"))
    problems: list[str] = []
    for map_id in named:
        if map_id not in catalog:
            problems.append(f"This lesson names map {map_id}, which is not on the course.")
    if lesson_asks_for_map(node, body) and not named:
        problems.append("This lesson asks the child to use a map, so it needs a stored map.")
    return problems


def tutor_map_lines(maps: object) -> list[str]:
    """Frozen maps for the tutor prompt: ids and labels, never path data."""
    lines: list[str] = []
    for item in check_course_maps(maps):
        places = ", ".join(f"{place['id']} ({place['label']})" for place in item["places"])
        routes = ", ".join(f"{route['id']} ({route['label']})" for route in item["routes"]) or "none"
        lines.append(
            f"Stored map {item['id']}: {item['title']}. Places: {places}. Routes: {routes}."
        )
    return lines


def resolve_tutor_map(diagram: object, frozen_maps: object) -> dict | None:
    """Turn a tutor map request into the stored figure the app draws."""
    if not isinstance(diagram, dict):
        return None
    if diagram.get("kind") != "map":
        return None
    allowed = {"kind", "map_id", "highlight_places", "highlight_routes"}
    if set(diagram) - allowed or "map_id" not in diagram:
        return None
    map_id = _ident(diagram.get("map_id"))
    stored = maps_by_id(frozen_maps).get(map_id or "")
    if stored is None:
        return None
    place_ids = {place["id"] for place in stored["places"]}
    route_ids = {route["id"] for route in stored["routes"]}
    highlights_places = diagram.get("highlight_places")
    highlights_routes = diagram.get("highlight_routes")
    if highlights_places is None:
        highlights_places = []
    if highlights_routes is None:
        highlights_routes = []
    if not isinstance(highlights_places, list) or not isinstance(highlights_routes, list):
        return None
    kept_places: list[str] = []
    for item in highlights_places:
        place_id = _ident(item)
        if place_id is None or place_id not in place_ids or place_id in kept_places:
            return None
        kept_places.append(place_id)
    kept_routes: list[str] = []
    for item in highlights_routes:
        route_id = _ident(item)
        if route_id is None or route_id not in route_ids or route_id in kept_routes:
            return None
        kept_routes.append(route_id)
    return {
        "kind": "map",
        "map_id": stored["id"],
        "title": stored["title"],
        "outline": stored["outline"],
        "places": [dict(place) for place in stored["places"]],
        "routes": [dict(route) for route in stored["routes"]],
        "highlight_places": kept_places,
        "highlight_routes": kept_routes,
        "caption": stored["caption"],
    }


_STORED_MAP_KEYS = frozenset(
    {
        "kind",
        "map_id",
        "title",
        "outline",
        "places",
        "routes",
        "highlight_places",
        "highlight_routes",
        "caption",
    }
)


def check_stored_map(raw: object) -> dict | None:
    """Re-check a resolved map already stored on a message."""
    if not isinstance(raw, dict) or set(raw) != _STORED_MAP_KEYS or raw.get("kind") != "map":
        return None
    stored = check_course_map(
        {
            "id": raw.get("map_id"),
            "title": raw.get("title"),
            "outline": raw.get("outline"),
            "places": raw.get("places"),
            "routes": raw.get("routes"),
            "caption": raw.get("caption"),
        }
    )
    if stored is None:
        return None
    resolved = resolve_tutor_map(
        {
            "kind": "map",
            "map_id": stored["id"],
            "highlight_places": raw.get("highlight_places") or [],
            "highlight_routes": raw.get("highlight_routes") or [],
        },
        [stored],
    )
    return resolved
