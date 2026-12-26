from app.course_maps import (
    check_course_map,
    check_stored_map,
    freeze_lesson_maps,
    lesson_asks_for_map,
    resolve_tutor_map,
)
from app.item_spec import store_spec
from app.lesson_diagram import check_lesson_diagram, kept_lesson_diagram, stored_lesson_diagram
from app.map_retrofit import RETROFIT


MAP = {
    "id": "m1",
    "title": "Pre-1914 Europe",
    "outline": "europe-1914",
    "places": [
        {"id": "german-empire", "label": "German Empire", "x": 48, "y": 38},
        {"id": "austria-hungary", "label": "Austria-Hungary", "x": 56, "y": 50},
    ],
    "routes": [],
    "caption": "Pre-1914 political labels.",
}


def test_course_map_checker_keeps_a_clean_map() -> None:
    assert check_course_map(MAP) == MAP


def test_course_map_checker_drops_unknown_outline_and_markup() -> None:
    bad = dict(MAP)
    bad["outline"] = "moon"
    assert check_course_map(bad) is None
    marked = dict(MAP)
    marked["title"] = "<b>Europe</b>"
    assert check_course_map(marked) is None


def test_store_spec_keeps_only_known_map_ids() -> None:
    stored = store_spec(
        {
            "big_question": "How could nationalism challenge empires?",
            "outcomes": [],
            "key_items": [],
            "map_ids": ["m1", "missing"],
        },
        known_map_ids={"m1"},
    )
    assert stored["map_ids"] == ["m1"]


def test_tutor_map_resolves_only_a_frozen_stored_map() -> None:
    frozen = freeze_lesson_maps([MAP], ["m1"])
    request = {
        "kind": "map",
        "map_id": "m1",
        "highlight_places": ["austria-hungary"],
        "highlight_routes": [],
    }
    resolved = resolve_tutor_map(request, frozen)
    assert resolved is not None
    assert resolved["outline"] == "europe-1914"
    assert resolved["highlight_places"] == ["austria-hungary"]
    assert kept_lesson_diagram(request, frozen_maps=frozen)["map_id"] == "m1"
    assert kept_lesson_diagram({**request, "map_id": "m9"}, frozen_maps=frozen) is None
    assert kept_lesson_diagram({**request, "highlight_places": ["paris"]}, frozen_maps=frozen) is None
    assert check_lesson_diagram(request) is None
    assert kept_lesson_diagram(request, intent="check", frozen_maps=frozen) is None
    leaked = dict(MAP)
    leaked_places = [dict(place) for place in MAP["places"]]
    leaked_places[0]["label"] = "The right answer"
    leaked["places"] = leaked_places
    frozen_leak = freeze_lesson_maps([leaked], ["m1"])
    assert kept_lesson_diagram(request, frozen_maps=frozen_leak, answer="The right answer") is None


def test_stored_map_recheck_and_unknown_kind_still_dropped() -> None:
    frozen = freeze_lesson_maps([MAP], ["m1"])
    stored = resolve_tutor_map(
        {"kind": "map", "map_id": "m1", "highlight_places": [], "highlight_routes": []},
        frozen,
    )
    assert stored_lesson_diagram(stored)["kind"] == "map"
    assert check_stored_map({"kind": "map"}) is None
    assert check_lesson_diagram({"kind": "map", "region": "Europe"}) is None


def test_figurative_map_does_not_ask_for_a_stored_map() -> None:
    node = {"title": "Alliance Systems", "description": "Prewar membership is a poor map of who fought with whom."}
    spec = {"outcomes": [{"text": "Explain how alliances spread a crisis."}], "key_items": []}
    assert lesson_asks_for_map(node, spec) is False
    asks = {
        "title": "Nationalism and National Identity",
        "description": "Use a pre-1914 map and its political labels.",
    }
    assert lesson_asks_for_map(asks, {"outcomes": [], "key_items": []}) is True


def test_retrofit_catalog_covers_the_planned_courses() -> None:
    assert set(RETROFIT) == {
        "ancient-greece",
        "causes-for-world-war-1",
        "victorian-england-2",
        "second-world-war",
    }
    for plan in RETROFIT.values():
        for item in plan["maps"]:
            assert check_course_map(item) == item
