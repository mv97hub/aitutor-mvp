"""Pending and accepted Natural Earth crop outlines on a goals course."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy.orm.exc import UnmappedInstanceError

from app.map_crop import (
    bake_region,
    check_course_outlines,
    check_pending_outline,
    clean_region_name,
    outline_ids,
)
from app.models import KcGoal


def _flag(goal: KcGoal, field: str) -> None:
    try:
        flag_modified(goal, field)
    except (UnmappedInstanceError, AttributeError):
        return


def course_outline_payload(goal: KcGoal) -> dict:
    pending = check_pending_outline(getattr(goal, "pending_map_outline", None))
    return {
        "map_outlines": check_course_outlines(getattr(goal, "map_outlines", None)),
        "pending_map_outline": pending,
    }


def accepted_outline_ids(goal: KcGoal) -> set[str]:
    return outline_ids(getattr(goal, "map_outlines", None))


def request_course_outline(goal: KcGoal, region: object) -> dict:
    """Bake a Natural Earth crop and hold it until the creator accepts."""
    if goal.lesson_format != "items":
        raise HTTPException(status_code=422, detail="A blocks course does not store maps.")
    name = clean_region_name(region)
    if name is None:
        raise HTTPException(status_code=422, detail="Name the region in a short phrase.")
    baked = bake_region(name)
    status = baked.get("status")
    if status == "catalog":
        goal.pending_map_outline = None
        _flag(goal, "pending_map_outline")
        return {
            "status": "catalog",
            "catalog_id": baked["catalog_id"],
            "message": baked["message"],
            **course_outline_payload(goal),
        }
    if status == "ambiguous":
        pending = check_pending_outline(baked)
        goal.pending_map_outline = pending
        _flag(goal, "pending_map_outline")
        return {"status": "ambiguous", **course_outline_payload(goal), "message": baked.get("message")}
    if status != "pending":
        raise HTTPException(status_code=422, detail=baked.get("message") or "That region could not be cropped.")
    pending = check_pending_outline(baked)
    if pending is None:
        raise HTTPException(status_code=422, detail="The Natural Earth crop did not pass the outline checker.")
    goal.pending_map_outline = pending
    _flag(goal, "pending_map_outline")
    goal.ready = False
    return {"status": "pending", **course_outline_payload(goal)}


def accept_course_outline(goal: KcGoal) -> dict:
    pending = check_pending_outline(getattr(goal, "pending_map_outline", None))
    if pending is None or pending.get("status") != "pending":
        raise HTTPException(status_code=422, detail="There is no crop waiting to accept.")
    outline = pending["outline"]
    stored = [item for item in check_course_outlines(getattr(goal, "map_outlines", None)) if item["id"] != outline["id"]]
    stored.append(outline)
    goal.map_outlines = stored
    goal.pending_map_outline = None
    _flag(goal, "map_outlines")
    _flag(goal, "pending_map_outline")
    goal.ready = False
    return course_outline_payload(goal)


def discard_course_outline(goal: KcGoal) -> dict:
    goal.pending_map_outline = None
    _flag(goal, "pending_map_outline")
    return course_outline_payload(goal)


def apply_proposed_region(goal: KcGoal, region: object) -> dict | None:
    """Lesson draft named a region. Hold a crop. Do not place labels yet."""
    name = clean_region_name(region)
    if name is None:
        return None
    baked = bake_region(name)
    status = baked.get("status")
    if status == "catalog":
        return baked
    if status == "ambiguous":
        pending = check_pending_outline(baked)
        if pending:
            goal.pending_map_outline = pending
            _flag(goal, "pending_map_outline")
        return baked
    if status != "pending":
        return baked
    pending = check_pending_outline(baked)
    if pending is None:
        return None
    # Already accepted: the draft can place labels on the stored outline.
    if pending["outline"]["id"] in accepted_outline_ids(goal):
        return {"status": "accepted", "outline": pending["outline"]}
    goal.pending_map_outline = pending
    _flag(goal, "pending_map_outline")
    return baked
