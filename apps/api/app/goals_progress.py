"""Goals progress from outcome depth, not leftover block rows."""

from __future__ import annotations

from app.item_spec import depth_rank
from app.models import KcSession


def _goal_rows(session: object | None) -> list[dict]:
    if session is None:
        return []
    raw_state = getattr(session, "item_state", None)
    state = raw_state if isinstance(raw_state, dict) else {}
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    rows = []
    for goal_id, row in goals.items():
        if not isinstance(row, dict):
            continue
        if str(row.get("priority") or "core") == "stretch":
            continue
        status = str(row.get("status") or "")
        helped = status == "shown_with_help" or row.get("depth_help") is True
        rank = depth_rank(row.get("depth_shown") or row.get("level_shown"))
        verdict = ""
        if status == "shown" or (rank > 0 and not helped and status != "shown_with_help"):
            verdict = "known" if status in {"shown", "shown_with_help"} or rank > 0 else ""
        if helped:
            verdict = "fragile"
        elif status == "shown":
            verdict = "known"
        elif rank > 0 and not verdict:
            verdict = "known"
        if not verdict and rank <= 0 and status in {"", "not_yet"}:
            continue
        rows.append(
            {
                "id": str(goal_id),
                "verdict": verdict or ("fragile" if helped else ""),
                "depth_shown": rank,
                "with_help": helped,
                "passed_on_first_try": verdict == "known" and not helped,
                "status": status,
            }
        )
    if rows:
        return rows
    leftover = getattr(session, "block_results", None)
    leftover = leftover if isinstance(leftover, list) else []
    return [item for item in leftover if isinstance(item, dict)]


def session_star_unit_from_goals(session: object) -> dict:
    rows = _goal_rows(session)
    completed = 0
    first_try = 0
    helped = 0
    depth_rungs = 0
    verdicts: list[str] = []
    for item in rows:
        rank = depth_rank(item.get("depth_shown"))
        if rank:
            depth_rungs += rank
        verdict = str(item.get("verdict") or "")
        if not verdict:
            outcome = str(item.get("outcome") or "")
            if outcome in {"passed", "known"}:
                verdict = "known"
            elif outcome == "fragile":
                verdict = "fragile"
        if not verdict and not rank:
            continue
        completed += 1
        if verdict:
            verdicts.append(verdict)
        if verdict == "fragile" or item.get("with_help") is True:
            helped += 1
        elif item.get("passed_on_first_try") is True or verdict == "known":
            first_try += 1
        if not rank and verdict:
            depth_rungs += 1
    finished = getattr(session, "status", "") == "completed"
    mastery = ""
    if finished and verdicts:
        mastery = "fragile" if "fragile" in verdicts else "known"
    return {
        "patch": False,
        "status": "completed" if finished else ("in_progress" if rows else "not_started"),
        "mastery": mastery,
        "shown_outcomes": completed,
        "first_try_outcomes_count": first_try,
        "helped_outcomes_count": helped,
        "depth_rungs": depth_rungs,
        "first_try_blocks_count": first_try,
        "revealed_blocks_count": helped,
    }


def outcome_counts_from_session(session: object) -> tuple[int, int, int]:
    """Shown outcomes, helped outcomes, and depth rungs on one session."""
    unit = session_star_unit_from_goals(session)
    return int(unit["shown_outcomes"]), int(unit["helped_outcomes_count"]), int(unit["depth_rungs"])
