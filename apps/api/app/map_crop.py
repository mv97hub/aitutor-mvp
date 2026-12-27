"""Crop Natural Earth land and borders to a named region.

The model may name a region in words. This module turns that name into a
bounding box, clips public-domain Natural Earth shapes, and writes SVG paths
on the same 320 by 220 canvas the catalog outlines use. Path data never comes
from a model reply.
"""

from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path

VIEW_WIDTH = 320
VIEW_HEIGHT = 220
PAD = 8
_DATA = Path(__file__).resolve().parent / "data"
_SPACE = re.compile(r"\s+")
_YEAR = re.compile(
    r"\b(?:in|of|around|circa|c\.?)?\s*\d{3,4}(?:\s*(?:bce|bc|ce|ad))?\b",
    re.IGNORECASE,
)
_CROP_ID = re.compile(r"^crop-[a-z0-9-]{1,26}$")
_MARKUP = re.compile(r"[<>&]|://|www\.|javascript:", re.IGNORECASE)
_SLUG = re.compile(r"[^a-z0-9]+")

# Catalog outlines stay the first choice when the named region is one of them.
CATALOG_ALIASES = {
    "aegean": "aegean",
    "aegean sea": "aegean",
    "aegean and nearby seas": "aegean",
    "europe-1914": "europe-1914",
    "pre-1914 europe": "europe-1914",
    "pre 1914 europe": "europe-1914",
    "europe 1914": "europe-1914",
    "britain-india": "britain-india",
    "britain to india": "britain-india",
    "ww2-theaters": "ww2-theaters",
    "ww2 theaters": "ww2-theaters",
    "second world war theaters": "ww2-theaters",
    "pacific": "pacific",
    "pacific campaigns": "pacific",
    "mediterranean": "mediterranean",
    "mediterranean sea": "mediterranean",
    "western-europe": "western-europe",
    "western europe": "western-europe",
    "normandy": "western-europe",
}

# Named regions that are not a single country. Values are country ADMIN names
# from Natural Earth 110m, or an explicit west, south, east, north box.
NAMED_REGIONS: dict[str, dict] = {
    "east asia": {
        "label": "East Asia",
        "countries": ["China", "Japan", "South Korea", "North Korea", "Taiwan", "Mongolia"],
    },
    "silk road": {
        "label": "Silk Road",
        "bbox": (20.0, 25.0, 120.0, 50.0),
    },
    "italian peninsula": {"label": "Italian peninsula", "countries": ["Italy"]},
    "italy in 1943": {"label": "Italian peninsula", "countries": ["Italy"]},
    "korea": {
        "label": "Korea",
        "candidates": ["South Korea", "North Korea"],
    },
    "korean peninsula": {
        "label": "Korean peninsula",
        "countries": ["South Korea", "North Korea"],
    },
    "scandinavia": {
        "label": "Scandinavia",
        "countries": ["Norway", "Sweden", "Finland", "Denmark"],
    },
    "southeast asia": {
        "label": "Southeast Asia",
        "countries": [
            "Myanmar",
            "Thailand",
            "Laos",
            "Vietnam",
            "Cambodia",
            "Malaysia",
            "Indonesia",
            "Philippines",
            "Brunei",
            "Singapore",
            "Timor-Leste",
        ],
    },
    "middle east": {
        "label": "Middle East",
        "countries": [
            "Turkey",
            "Syria",
            "Lebanon",
            "Israel",
            "Jordan",
            "Iraq",
            "Iran",
            "Saudi Arabia",
            "Yemen",
            "Oman",
            "United Arab Emirates",
            "Qatar",
            "Kuwait",
            "Egypt",
        ],
    },
    "west africa": {
        "label": "West Africa",
        "bbox": (-18.0, 4.0, 16.0, 20.0),
    },
    "andes": {
        "label": "Andes",
        "countries": ["Colombia", "Ecuador", "Peru", "Bolivia", "Chile", "Argentina"],
    },
}


def crop_id_ok(value: object) -> bool:
    return isinstance(value, str) and bool(_CROP_ID.match(value))


def _trim(value: object) -> str:
    return _SPACE.sub(" ", str(value or "")).strip()


def clean_region_name(value: object) -> str | None:
    text = _trim(value)
    if not text or len(text) > 80:
        return None
    if any(ord(char) < 32 for char in text):
        return None
    if _MARKUP.search(text):
        return None
    return text


def normalize_region(value: object) -> str:
    text = clean_region_name(value) or ""
    text = _YEAR.sub(" ", text)
    text = _SPACE.sub(" ", text).strip(" ,.-")
    folded = text.casefold()
    if folded.startswith("the "):
        folded = folded[4:]
    return folded


def slug_region(label: str) -> str:
    slug = _SLUG.sub("-", label.casefold()).strip("-")
    slug = slug[:26] or "region"
    if slug[0].isdigit():
        slug = f"r-{slug}"[:26]
    return f"crop-{slug}"[:32]


@lru_cache(maxsize=1)
def _land() -> list[dict]:
    payload = json.loads((_DATA / "ne_50m_land.geojson").read_text())
    return list(payload.get("features") or [])


@lru_cache(maxsize=1)
def _countries() -> list[dict]:
    payload = json.loads((_DATA / "ne_110m_admin_0_countries.geojson").read_text())
    return list(payload.get("features") or [])


def _country_name(feature: dict) -> str:
    props = feature.get("properties") or {}
    return str(props.get("ADMIN") or props.get("NAME") or "").strip()


@lru_cache(maxsize=1)
def _country_index() -> dict[str, dict]:
    index: dict[str, dict] = {}
    for feature in _countries():
        props = feature.get("properties") or {}
        name = _country_name(feature)
        if not name:
            continue
        index[name.casefold()] = feature
        for key in ("NAME", "NAME_LONG", "FORMAL_EN", "ISO_A2", "ISO_A3", "ADM0_A3"):
            alias = str(props.get(key) or "").strip()
            if alias and alias not in ("-99", "-1"):
                index.setdefault(alias.casefold(), feature)
    index["usa"] = index.get("united states of america", index.get("united states", {}))
    index["united states"] = index.get("united states of america", {})
    index["uk"] = index.get("united kingdom", {})
    index["south korea"] = index.get("south korea") or index.get("republic of korea") or {}
    index["north korea"] = index.get("north korea") or index.get("dem. rep. korea") or {}
    return {key: value for key, value in index.items() if value}


def _walk_coords(geom: object):
    if not isinstance(geom, dict):
        return
    kind = geom.get("type")
    coords = geom.get("coordinates")
    if kind == "Polygon" and isinstance(coords, list):
        for ring in coords:
            if isinstance(ring, list):
                for point in ring:
                    if isinstance(point, (list, tuple)) and len(point) >= 2:
                        yield float(point[0]), float(point[1])
    elif kind == "MultiPolygon" and isinstance(coords, list):
        for polygon in coords:
            yield from _walk_coords({"type": "Polygon", "coordinates": polygon})
    elif kind == "LineString" and isinstance(coords, list):
        for point in coords:
            if isinstance(point, (list, tuple)) and len(point) >= 2:
                yield float(point[0]), float(point[1])
    elif kind == "MultiLineString" and isinstance(coords, list):
        for line in coords:
            yield from _walk_coords({"type": "LineString", "coordinates": line})


def geom_bbox(geom: object) -> tuple[float, float, float, float] | None:
    points = list(_walk_coords(geom))
    if not points:
        return None
    lons = [point[0] for point in points]
    lats = [point[1] for point in points]
    return (min(lons), min(lats), max(lons), max(lats))


def _pad_bbox(bbox: tuple[float, float, float, float], pad: float = 0.08) -> tuple[float, float, float, float]:
    west, south, east, north = bbox
    lon_span = max(east - west, 0.4)
    lat_span = max(north - south, 0.4)
    west -= lon_span * pad
    east += lon_span * pad
    south -= lat_span * pad
    north += lat_span * pad
    west = max(-180.0, west)
    east = min(180.0, east)
    south = max(-85.0, south)
    north = min(85.0, north)
    if east - west < 0.4:
        mid = (east + west) / 2
        west, east = mid - 0.2, mid + 0.2
    if north - south < 0.4:
        mid = (north + south) / 2
        south, north = mid - 0.2, mid + 0.2
    return (west, south, east, north)


def _union_bbox(boxes: list[tuple[float, float, float, float]]) -> tuple[float, float, float, float] | None:
    if not boxes:
        return None
    return (
        min(item[0] for item in boxes),
        min(item[1] for item in boxes),
        max(item[2] for item in boxes),
        max(item[3] for item in boxes),
    )


def _country_bbox(name: str) -> tuple[float, float, float, float] | None:
    feature = _country_index().get(name.casefold())
    if not feature:
        return None
    return geom_bbox(feature.get("geometry"))


def resolve_region(value: object) -> dict:
    """Turn a region name into a catalog outline, a crop box, or candidates."""
    raw = clean_region_name(value)
    if raw is None:
        return {"status": "unknown", "message": "Name the region in a short phrase."}
    key = normalize_region(raw)
    if not key:
        return {"status": "unknown", "message": "Name the region in a short phrase."}
    catalog = CATALOG_ALIASES.get(key)
    if catalog:
        return {
            "status": "catalog",
            "catalog_id": catalog,
            "label": raw,
            "message": f"That region is the catalog outline {catalog}.",
        }
    named = NAMED_REGIONS.get(key)
    if named is None:
        for alias, spec in NAMED_REGIONS.items():
            if alias in key:
                named = spec
                break
    if named and named.get("candidates"):
        candidates = []
        for name in named["candidates"]:
            bbox = _country_bbox(name)
            if bbox:
                candidates.append({"id": slug_region(name), "label": name, "region": name})
        return {
            "status": "ambiguous",
            "label": named.get("label") or raw,
            "candidates": candidates,
            "message": "That name matches more than one region. Pick one.",
        }
    if named and named.get("bbox"):
        bbox = _pad_bbox(tuple(named["bbox"]))  # type: ignore[arg-type]
        label = str(named.get("label") or raw)
        return {"status": "crop", "label": label, "region": raw, "bbox": bbox, "id": slug_region(label)}
    if named and named.get("countries"):
        boxes = [box for name in named["countries"] if (box := _country_bbox(name))]
        union = _union_bbox(boxes)
        if union is None:
            return {"status": "unknown", "message": "That region could not be placed on the Natural Earth map."}
        label = str(named.get("label") or raw)
        return {
            "status": "crop",
            "label": label,
            "region": raw,
            "bbox": _pad_bbox(union),
            "id": slug_region(label),
        }
    country = _country_index().get(key)
    if country:
        bbox = geom_bbox(country.get("geometry"))
        if bbox is None:
            return {"status": "unknown", "message": "That country could not be placed on the Natural Earth map."}
        label = _country_name(country) or raw
        return {
            "status": "crop",
            "label": label,
            "region": raw,
            "bbox": _pad_bbox(bbox),
            "id": slug_region(label),
        }
    # Partial country match: "Japan islands" still finds Japan.
    hits = []
    for name, feature in _country_index().items():
        if len(name) < 4:
            continue
        if name == key or (len(key) >= 4 and (key in name or name in key)):
            label = _country_name(feature)
            if label and label not in hits:
                hits.append(label)
    if len(hits) == 1:
        return resolve_region(hits[0])
    if len(hits) > 1:
        candidates = [{"id": slug_region(name), "label": name, "region": name} for name in hits[:6]]
        return {
            "status": "ambiguous",
            "label": raw,
            "candidates": candidates,
            "message": "That name matches more than one region. Pick one.",
        }
    return {
        "status": "unknown",
        "message": "That region is not a catalog outline, a named region, or a country on the Natural Earth map.",
    }


def _clip_edge(points: list[tuple[float, float]], inside, intersect) -> list[tuple[float, float]]:
    if not points:
        return []
    kept: list[tuple[float, float]] = []
    prev = points[-1]
    prev_in = inside(prev)
    for current in points:
        curr_in = inside(current)
        if curr_in:
            if not prev_in:
                kept.append(intersect(prev, current))
            kept.append(current)
        elif prev_in:
            kept.append(intersect(prev, current))
        prev = current
        prev_in = curr_in
    return kept


def clip_ring(ring: list[tuple[float, float]], bbox: tuple[float, float, float, float]) -> list[tuple[float, float]]:
    west, south, east, north = bbox

    def clip(points, inside, intersect):
        return _clip_edge(points, inside, intersect)

    def ix_x(a, b, x):
        if b[0] == a[0]:
            return (x, a[1])
        t = (x - a[0]) / (b[0] - a[0])
        return (x, a[1] + t * (b[1] - a[1]))

    def ix_y(a, b, y):
        if b[1] == a[1]:
            return (a[0], y)
        t = (y - a[1]) / (b[1] - a[1])
        return (a[0] + t * (b[0] - a[0]), y)

    points = ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else list(ring)
    points = clip(points, lambda p: p[0] >= west, lambda a, b: ix_x(a, b, west))
    points = clip(points, lambda p: p[0] <= east, lambda a, b: ix_x(a, b, east))
    points = clip(points, lambda p: p[1] >= south, lambda a, b: ix_y(a, b, south))
    points = clip(points, lambda p: p[1] <= north, lambda a, b: ix_y(a, b, north))
    return points


def _liang(a: tuple[float, float], b: tuple[float, float], bbox: tuple[float, float, float, float]):
    west, south, east, north = bbox
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    p = (-dx, dx, -dy, dy)
    q = (a[0] - west, east - a[0], a[1] - south, north - a[1])
    u1, u2 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if pi == 0:
            if qi < 0:
                return None
            continue
        t = qi / pi
        if pi < 0:
            if t > u2:
                return None
            if t > u1:
                u1 = t
        else:
            if t < u1:
                return None
            if t < u2:
                u2 = t
    return ((a[0] + u1 * dx, a[1] + u1 * dy), (a[0] + u2 * dx, a[1] + u2 * dy))


def clip_line(line: list[tuple[float, float]], bbox: tuple[float, float, float, float]) -> list[list[tuple[float, float]]]:
    parts: list[list[tuple[float, float]]] = []
    current: list[tuple[float, float]] = []
    for index in range(len(line) - 1):
        clipped = _liang(line[index], line[index + 1], bbox)
        if clipped is None:
            if len(current) >= 2:
                parts.append(current)
            current = []
            continue
        start, end = clipped
        if not current:
            current = [start, end]
        elif abs(current[-1][0] - start[0]) > 1e-9 or abs(current[-1][1] - start[1]) > 1e-9:
            if len(current) >= 2:
                parts.append(current)
            current = [start, end]
        else:
            current.append(end)
    if len(current) >= 2:
        parts.append(current)
    return parts


def _projector(bbox: tuple[float, float, float, float]):
    west, south, east, north = bbox
    mid = math.radians((south + north) / 2)
    geo_w = max((east - west) * max(math.cos(mid), 0.2), 0.2)
    geo_h = max(north - south, 0.2)
    view_w = VIEW_WIDTH - 2 * PAD
    view_h = VIEW_HEIGHT - 2 * PAD
    scale = min(view_w / geo_w, view_h / geo_h)
    draw_w = geo_w * scale
    draw_h = geo_h * scale
    origin_x = PAD + (view_w - draw_w) / 2
    origin_y = PAD + (view_h - draw_h) / 2

    def project(point: tuple[float, float]) -> tuple[float, float]:
        lon, lat = point
        x = origin_x + ((lon - west) * max(math.cos(mid), 0.2)) * scale
        y = origin_y + (north - lat) * scale
        return (x, y)

    return project


def _simplify(points: list[tuple[float, float]], min_dist: float = 0.35) -> list[tuple[float, float]]:
    if len(points) <= 2:
        return points
    kept = [points[0]]
    for point in points[1:-1]:
        last = kept[-1]
        if math.hypot(point[0] - last[0], point[1] - last[1]) >= min_dist:
            kept.append(point)
    kept.append(points[-1])
    return kept


def _fmt(value: float) -> str:
    text = f"{value:.1f}"
    return text[:-2] if text.endswith(".0") else text


def ring_path(points: list[tuple[float, float]], close: bool) -> str | None:
    cleaned = _simplify(points)
    if close and len(cleaned) < 3:
        return None
    if not close and len(cleaned) < 2:
        return None
    parts = [f"M{_fmt(cleaned[0][0])} {_fmt(cleaned[0][1])}"]
    for point in cleaned[1:]:
        parts.append(f"L{_fmt(point[0])} {_fmt(point[1])}")
    if close:
        parts.append("Z")
    return "".join(parts)


def _rings(geom: object) -> list[list[tuple[float, float]]]:
    rings: list[list[tuple[float, float]]] = []
    if not isinstance(geom, dict):
        return rings
    kind = geom.get("type")
    coords = geom.get("coordinates")
    polygons = []
    if kind == "Polygon" and isinstance(coords, list):
        polygons = [coords]
    elif kind == "MultiPolygon" and isinstance(coords, list):
        polygons = [item for item in coords if isinstance(item, list)]
    for polygon in polygons:
        if not polygon:
            continue
        exterior = polygon[0]
        if not isinstance(exterior, list):
            continue
        ring = []
        for point in exterior:
            if isinstance(point, (list, tuple)) and len(point) >= 2:
                ring.append((float(point[0]), float(point[1])))
        if len(ring) >= 3:
            rings.append(ring)
    return rings


def _bbox_hits(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def crop_bbox(bbox: tuple[float, float, float, float]) -> dict:
    """Clip Natural Earth land and country borders to bbox and project them."""
    project = _projector(bbox)
    land: list[str] = []
    for feature in _land():
        feature_box = geom_bbox(feature.get("geometry"))
        if feature_box is None or not _bbox_hits(feature_box, bbox):
            continue
        for ring in _rings(feature.get("geometry")):
            clipped = clip_ring(ring, bbox)
            path = ring_path([project(point) for point in clipped], close=True)
            if path:
                land.append(path)
    borders: list[str] = []
    for feature in _countries():
        feature_box = geom_bbox(feature.get("geometry"))
        if feature_box is None or not _bbox_hits(feature_box, bbox):
            continue
        for ring in _rings(feature.get("geometry")):
            for part in clip_line(ring, bbox):
                path = ring_path([project(point) for point in part], close=False)
                if path:
                    borders.append(path)
    return {"land": land, "borders": borders}


def bake_region(value: object) -> dict:
    """Resolve a region name and, when it is a crop, bake Natural Earth paths."""
    resolved = resolve_region(value)
    if resolved.get("status") != "crop":
        return resolved
    shapes = crop_bbox(resolved["bbox"])
    if not shapes["land"]:
        return {"status": "unknown", "message": "The Natural Earth crop for that region had no land."}
    outline = {
        "id": resolved["id"],
        "label": resolved["label"],
        "region": resolved["region"],
        "source": "natural-earth",
        "bbox": [round(item, 4) for item in resolved["bbox"]],
        "land": shapes["land"],
        "borders": shapes["borders"],
    }
    return {"status": "pending", "outline": outline, "label": resolved["label"], "region": resolved["region"]}


def check_course_outline(raw: object) -> dict | None:
    """Keep one stored crop outline. Path data must already be on the record."""
    if not isinstance(raw, dict):
        return None
    outline_id = _trim(raw.get("id")).lower()
    label = clean_region_name(raw.get("label"))
    region = clean_region_name(raw.get("region")) or label
    if not crop_id_ok(outline_id) or label is None or region is None:
        return None
    if raw.get("source") != "natural-earth":
        return None
    land = raw.get("land")
    borders = raw.get("borders")
    if not isinstance(land, list) or not land or not isinstance(borders, list):
        return None
    cleaned_land = [_path(item) for item in land]
    cleaned_borders = [_path(item) for item in borders]
    if any(item is None for item in cleaned_land) or any(item is None for item in cleaned_borders):
        return None
    bbox = raw.get("bbox")
    cleaned_bbox = None
    if isinstance(bbox, list) and len(bbox) == 4 and all(isinstance(item, (int, float)) and not isinstance(item, bool) for item in bbox):
        cleaned_bbox = [round(float(item), 4) for item in bbox]
    stored = {
        "id": outline_id,
        "label": label,
        "region": region,
        "source": "natural-earth",
        "land": cleaned_land,
        "borders": cleaned_borders,
    }
    if cleaned_bbox is not None:
        stored["bbox"] = cleaned_bbox
    return stored


def _path(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or len(text) > 20000:
        return None
    if not re.fullmatch(r"[MLZ0-9.\- ]+", text):
        return None
    if "M" not in text:
        return None
    return text


def check_course_outlines(raw: object) -> list[dict]:
    if not isinstance(raw, list):
        return []
    kept: list[dict] = []
    seen: set[str] = set()
    for item in raw:
        checked = check_course_outline(item)
        if checked is None or checked["id"] in seen:
            continue
        seen.add(checked["id"])
        kept.append(checked)
    return kept


def check_pending_outline(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    status = raw.get("status")
    if status == "ambiguous":
        candidates = []
        for item in raw.get("candidates") or []:
            if not isinstance(item, dict):
                continue
            label = clean_region_name(item.get("label") or item.get("region"))
            if label:
                candidates.append({"id": slug_region(label), "label": label, "region": label})
        if not candidates:
            return None
        return {
            "status": "ambiguous",
            "label": clean_region_name(raw.get("label")) or "Region",
            "candidates": candidates,
            "message": _trim(raw.get("message")) or "That name matches more than one region. Pick one.",
        }
    outline = check_course_outline(raw.get("outline") if "outline" in raw else raw)
    if outline is None:
        return None
    return {"status": "pending", "outline": outline, "label": outline["label"], "region": outline["region"]}


def outline_ids(raw: object) -> set[str]:
    return {item["id"] for item in check_course_outlines(raw)}


def freeze_lesson_outlines(course_outlines: object, maps: object) -> list[dict]:
    """Copy the crop outlines named by frozen maps."""
    needed = set()
    if isinstance(maps, list):
        for item in maps:
            if isinstance(item, dict) and crop_id_ok(item.get("outline")):
                needed.add(item["outline"])
    return [item for item in check_course_outlines(course_outlines) if item["id"] in needed]
