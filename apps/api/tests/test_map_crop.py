from app.course_maps import check_course_map, freeze_lesson_maps, resolve_tutor_map
from app.course_outlines import apply_proposed_region
from app.map_crop import (
    bake_region,
    check_course_outline,
    freeze_lesson_outlines,
    resolve_region,
)


def test_catalog_region_stays_on_the_seven_outlines() -> None:
    resolved = resolve_region("Mediterranean")
    assert resolved["status"] == "catalog"
    assert resolved["catalog_id"] == "mediterranean"


def test_named_region_bakes_natural_earth_paths() -> None:
    baked = bake_region("East Asia")
    assert baked["status"] == "pending"
    outline = baked["outline"]
    assert outline["id"] == "crop-east-asia"
    assert outline["source"] == "natural-earth"
    assert outline["land"]
    assert all(path.startswith("M") for path in outline["land"])
    assert check_course_outline(outline)["id"] == "crop-east-asia"


def test_year_is_stripped_and_japan_crops() -> None:
    baked = bake_region("Japan in 1943")
    assert baked["status"] == "pending"
    assert baked["outline"]["id"] == "crop-japan"
    assert len(baked["outline"]["land"]) >= 3


def test_ambiguous_korea_asks_for_a_pick() -> None:
    resolved = resolve_region("Korea")
    assert resolved["status"] == "ambiguous"
    labels = {item["label"] for item in resolved["candidates"]}
    assert labels == {"South Korea", "North Korea"}


def test_unknown_region_is_rejected() -> None:
    resolved = resolve_region("Atlantis")
    assert resolved["status"] == "unknown"


def test_crop_map_checker_accepts_crop_id_and_drops_invented_outline() -> None:
    crop_map = {
        "id": "m2",
        "title": "Japan",
        "outline": "crop-japan",
        "places": [
            {"id": "tokyo", "label": "Tokyo", "x": 62, "y": 58},
            {"id": "kyoto", "label": "Kyoto", "x": 48, "y": 62},
        ],
        "routes": [],
        "caption": "Japan from Natural Earth.",
    }
    assert check_course_map(crop_map)["outline"] == "crop-japan"
    assert check_course_map(crop_map, extra_outlines=set()) is None
    assert check_course_map(crop_map, extra_outlines={"crop-japan"})["outline"] == "crop-japan"
    bad = dict(crop_map)
    bad["outline"] = "moon"
    assert check_course_map(bad) is None
    frozen = freeze_lesson_maps([crop_map], ["m2"])
    resolved = resolve_tutor_map(
        {"kind": "map", "map_id": "m2", "highlight_places": ["tokyo"], "highlight_routes": []},
        frozen,
    )
    assert resolved is not None
    assert resolved["outline"] == "crop-japan"


def test_freeze_copies_only_named_crop_outlines() -> None:
    japan = bake_region("Japan")["outline"]
    east = bake_region("East Asia")["outline"]
    frozen_maps = [{"id": "m2", "outline": "crop-japan"}]
    copied = freeze_lesson_outlines([japan, east], frozen_maps)
    assert [item["id"] for item in copied] == ["crop-japan"]


class _Goal:
    lesson_format = "items"
    maps = []
    map_outlines = []
    pending_map_outline = None
    ready = True


def test_proposed_region_holds_a_pending_crop() -> None:
    goal = _Goal()
    result = apply_proposed_region(goal, "East Asia")
    assert result is not None
    assert result["status"] == "pending"
    assert goal.pending_map_outline["status"] == "pending"
    assert goal.pending_map_outline["outline"]["land"]
    assert goal.maps == []
