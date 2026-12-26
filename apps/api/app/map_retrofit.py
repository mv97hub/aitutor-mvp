"""Authored maps for live research courses that already ask for a map.

This writes course data. It does not generate a map during a lesson, and it
does not rewrite lesson outcomes.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.course_maps import check_course_maps
from app.item_spec import store_spec
from app.models import KcGoal, KcNode

RETROFIT = {
    "ancient-greece": {
        "maps": [
            {
                "id": "m1",
                "title": "Aegean trade and colonization",
                "outline": "aegean",
                "places": [
                    {"id": "aegean", "label": "Aegean", "x": 42, "y": 48},
                    {"id": "athens", "label": "Athens", "x": 38, "y": 46},
                    {"id": "syracuse", "label": "Syracuse", "x": 28, "y": 72},
                    {"id": "black-sea", "label": "Black Sea", "x": 78, "y": 22},
                ],
                "routes": [
                    {
                        "id": "aegean-west",
                        "label": "Aegean to Sicily",
                        "place_ids": ["aegean", "syracuse"],
                    },
                    {
                        "id": "aegean-north",
                        "label": "Aegean to Black Sea",
                        "place_ids": ["athens", "black-sea"],
                    },
                ],
                "caption": "Sea routes from the Aegean to Sicily and the Black Sea.",
            }
        ],
        "lessons": {"archaic-greece-trade-and-colonization": ["m1"]},
    },
    "causes-for-world-war-1": {
        "maps": [
            {
                "id": "m1",
                "title": "Pre-1914 Europe",
                "outline": "europe-1914",
                "places": [
                    {"id": "german-empire", "label": "German Empire", "x": 36, "y": 42},
                    {"id": "austria-hungary", "label": "Austria-Hungary", "x": 52, "y": 46},
                    {"id": "south-slavs", "label": "South Slavs", "x": 44, "y": 66},
                    {"id": "serbia", "label": "Serbia", "x": 66, "y": 72},
                ],
                "routes": [],
                "caption": "Pre-1914 political labels for Germany, Austria-Hungary, and South Slavs.",
            }
        ],
        "lessons": {
            "nationalism-and-national-identity": ["m1"],
            # Live description asks for a worked map of the Triple Alliance and Triple Entente.
            "alliance-systems-and-security": ["m1"],
        },
    },
    "victorian-england-2": {
        "maps": [
            {
                "id": "m1",
                "title": "Britain-India connection",
                "outline": "britain-india",
                "places": [
                    {"id": "britain", "label": "Britain", "x": 18, "y": 28},
                    {"id": "india", "label": "India", "x": 78, "y": 52},
                    {"id": "suez", "label": "Suez route", "x": 48, "y": 58},
                ],
                "routes": [
                    {
                        "id": "britain-india",
                        "label": "Britain to India",
                        "place_ids": ["britain", "suez", "india"],
                    }
                ],
                "caption": "A route connecting Britain and India.",
            }
        ],
        "lessons": {"britain-and-its-empire": ["m1"]},
    },
    "second-world-war": {
        "maps": [
            {
                "id": "m1",
                "title": "War theaters",
                "outline": "ww2-theaters",
                "places": [
                    {"id": "europe", "label": "Europe", "x": 28, "y": 34},
                    {"id": "north-africa", "label": "North Africa", "x": 28, "y": 70},
                    {"id": "soviet-union", "label": "Soviet Union", "x": 66, "y": 30},
                    {"id": "pacific", "label": "Pacific", "x": 80, "y": 68},
                ],
                "routes": [],
                "caption": "Europe, North Africa, the Soviet Union, and the Pacific.",
            },
            {
                "id": "m2",
                "title": "Pacific campaigns",
                "outline": "pacific",
                "places": [
                    {"id": "guadalcanal", "label": "Guadalcanal", "x": 42, "y": 70},
                    {"id": "gilberts", "label": "Gilbert Islands", "x": 48, "y": 36},
                    {"id": "marshalls", "label": "Marshall Islands", "x": 62, "y": 30},
                    {"id": "marianas", "label": "Marianas", "x": 70, "y": 28},
                    {"id": "philippines", "label": "Philippines", "x": 78, "y": 58},
                    {"id": "japan", "label": "Japan", "x": 86, "y": 22},
                ],
                "routes": [
                    {
                        "id": "central-pacific",
                        "label": "Central Pacific",
                        "place_ids": ["gilberts", "marshalls", "marianas", "japan"],
                    },
                    {
                        "id": "southwest-pacific",
                        "label": "Southwest Pacific",
                        "place_ids": ["guadalcanal", "philippines"],
                    },
                ],
                "caption": "Guadalcanal and later Pacific stops toward Japan.",
            },
            {
                "id": "m3",
                "title": "North Africa and Italy",
                "outline": "mediterranean",
                "places": [
                    {"id": "north-africa", "label": "North Africa", "x": 40, "y": 78},
                    {"id": "sicily", "label": "Sicily", "x": 46, "y": 58},
                    {"id": "italy", "label": "Italy", "x": 48, "y": 32},
                ],
                "routes": [
                    {
                        "id": "north-to-italy",
                        "label": "North Africa to Italy",
                        "place_ids": ["north-africa", "sicily", "italy"],
                    }
                ],
                "caption": "North Africa, then Sicily, then Italy.",
            },
            {
                "id": "m4",
                "title": "Western Allied advance",
                "outline": "western-europe",
                "places": [
                    {"id": "normandy", "label": "Normandy", "x": 32, "y": 42},
                    {"id": "paris", "label": "Paris", "x": 42, "y": 48},
                    {"id": "germany", "label": "Germany", "x": 68, "y": 40},
                ],
                "routes": [
                    {
                        "id": "west-advance",
                        "label": "Normandy to Germany",
                        "place_ids": ["normandy", "paris", "germany"],
                    }
                ],
                "caption": "Normandy, Paris, and the advance toward Germany.",
            },
        ],
        "lessons": {
            "the-war-s-timeline-and-theaters": ["m1"],
            "the-war-becomes-global": ["m1"],
            "the-pacific-campaigns": ["m2"],
            "the-north-african-and-italian-campaigns": ["m3"],
            "d-day-and-the-liberation-of-western-euro": ["m4"],
        },
    },
}


def retrofit_course_maps(db: Session, goal: KcGoal) -> dict:
    """Attach stored maps to one course. Existing chats stay. Ready stays ready."""
    plan = RETROFIT.get(goal.code)
    if plan is None:
        return {"code": goal.code, "changed": False, "reason": "not a retrofit course"}
    maps = check_course_maps(plan["maps"])
    goal.maps = maps
    flag_modified(goal, "maps")
    attached: list[str] = []
    node_ids = list(goal.target_kc_ids or [])
    nodes = list(db.scalars(select(KcNode).where(KcNode.id.in_(node_ids)))) if node_ids else []
    by_code = {node.code: node for node in nodes}
    for code, map_ids in plan["lessons"].items():
        node = by_code.get(code)
        if node is None:
            continue
        spec = store_spec(node.learning_spec if isinstance(node.learning_spec, dict) else {}, audience=goal.audience)
        if not spec:
            continue
        spec["map_ids"] = list(map_ids)
        node.learning_spec = spec
        flag_modified(node, "learning_spec")
        attached.append(code)
    db.flush()
    return {"code": goal.code, "changed": True, "ready": bool(goal.ready), "lessons": attached, "maps": [item["id"] for item in maps]}


def retrofit_live_map_courses(db: Session) -> list[dict]:
    rows = []
    for code in RETROFIT:
        goal = db.scalar(select(KcGoal).where(KcGoal.code == code))
        if goal is None:
            rows.append({"code": code, "changed": False, "reason": "course missing"})
            continue
        rows.append(retrofit_course_maps(db, goal))
    return rows
