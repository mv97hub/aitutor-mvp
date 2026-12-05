"""Mastery-Aligned CURR Habit Engine (DFA-10 & DFA-12).

Implements:
- Duolingo's 6-state CURR Markov habit engine (`new`, `current`, `at_risk_wau`, `reactivated`, `resurrected`, `dormant`)
- Freeze Shields (`0..2`) + zero-shame 48-hour Streak Repair (`DFA-GATE-ETHICS`)
- 3 Tiered Mastery Daily Quests (`bronze`, `silver`, `gold`) with Anti-XP-Farming Lock (`RS_k(t) >= 0.65` -> 0 Sparks)
- Overnight Sleep-Consolidation Retrieval Chests (`maturing -> ready -> claimed | expired`)
- Calm Scholar Workshop (Sparks -> Shield refill or calm avatar frames/trail themes, zero paywalls)
- Parent Dinner-Table Milestone Badges & Optional Household Sibling Co-Op Quests (`DFA-12`)

Quarantine invariant (`DFA-GATE-QUARANTINE`):
- Never imports `kc`, `kc_prompt`, `kc_loop`, or `block_score`.
- Immediately no-ops for synthetic harness students (`is_harness_student_or_session`).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.graph2.state import is_harness_student_or_session
from app.kc_placement import boosted_stability_on_warmup_pass
from app.models import (
    KcNode,
    KcState,
    LearnerDailyQuest,
    LearnerHabitState,
    Parent,
    ParentStudent,
    SleepConsolidationChest,
    Student,
)

REVISION_ID_053 = "053_learner_habit_engine"
REVISION_ID_054 = "054_parent_habit_milestones"

SPARKS_BRONZE = 10
SPARKS_SILVER = 20
SPARKS_GOLD = 30
SPARKS_SLEEP_CHEST = 25
SHIELD_REFILL_COST = 30

WORKSHOP_CATALOG: tuple[dict, ...] = (
    {"id": "shield_refill", "kind": "shield", "title": "Freeze Shield Refill", "cost": SHIELD_REFILL_COST},
    {"id": "frame_starlight", "kind": "cosmetic", "title": "Starlight Avatar Frame", "cost": 40},
    {"id": "trail_aurora", "kind": "cosmetic", "title": "Aurora Winding Path Trail", "cost": 60},
    {"id": "frame_botanical", "kind": "cosmetic", "title": "Botanical Scholar Frame", "cost": 50},
)


def _utc(dt: datetime | None = None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _zone(tz_name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo((tz_name or "UTC").strip() or "UTC")
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def _local_date(now_utc: datetime, tz_name: str | None) -> date:
    return now_utc.astimezone(_zone(tz_name)).date()


def _default_quests_json() -> dict:
    return {
        "bronze": {
            "tier": "bronze",
            "title": "Warm Up Your Brain",
            "subtitle": "Finish 1 memory boost or 2 stage checks",
            "progress": 0,
            "target": 2,
            "completed": False,
            "sparks": SPARKS_BRONZE,
        },
        "silver": {
            "tier": "silver",
            "title": "Advance Your Path",
            "subtitle": "Complete 1 stage on your Course Path",
            "progress": 0,
            "target": 1,
            "completed": False,
            "sparks": SPARKS_SILVER,
        },
        "gold": {
            "tier": "gold",
            "title": "Deep Thinking Spark",
            "subtitle": "Explain an idea in your own words or recover from a tough step",
            "progress": 0,
            "target": 1,
            "completed": False,
            "sparks": SPARKS_GOLD,
        },
    }


def _get_or_create_habit_state(db: Session, student: Student, now_utc: datetime) -> LearnerHabitState:
    row = db.get(LearnerHabitState, student.id)
    if row is None:
        row = LearnerHabitState(
            student_id=student.id,
            timezone="UTC",
            markov_state="new",
            rhythm_streak_days=0,
            longest_streak_days=0,
            total_active_days=0,
            prior_streak_before_break=0,
            last_qualified_date=None,
            freeze_shields=2,
            repair_eligible_until=None,
            sparks_balance=0,
            unlocked_cosmetics=[],
            monthly_badges={},
            updated_at=now_utc,
        )
        db.add(row)
        db.flush()
    return row


def _get_or_create_daily_quest(db: Session, student_id: uuid.UUID, ldate: date, now_utc: datetime) -> LearnerDailyQuest:
    row = db.scalar(
        select(LearnerDailyQuest).where(
            LearnerDailyQuest.student_id == student_id,
            LearnerDailyQuest.local_date == ldate,
        )
    )
    if row is None:
        row = LearnerDailyQuest(
            student_id=student_id,
            local_date=ldate,
            quests_json=_default_quests_json(),
            daily_done_celebrated=False,
            quest_points_earned=0,
            updated_at=now_utc,
        )
        db.add(row)
        db.flush()
    return row


def _refresh_sleep_chests(db: Session, student_id: uuid.UUID, now_utc: datetime) -> list[SleepConsolidationChest]:
    chests = list(
        db.scalars(
            select(SleepConsolidationChest).where(
                SleepConsolidationChest.student_id == student_id,
                SleepConsolidationChest.status.in_(["maturing", "ready"]),
            )
        )
    )
    ready_rows: list[SleepConsolidationChest] = []
    for chest in chests:
        unlocks = _utc(chest.unlocks_at)
        expires = _utc(chest.expires_at)
        if now_utc >= expires:
            chest.status = "expired"
        elif now_utc >= unlocks:
            chest.status = "ready"
            ready_rows.append(chest)
    db.flush()
    return ready_rows


def _qualify_day_if_needed(hstate: LearnerHabitState, ldate: date, now_utc: datetime) -> None:
    last = hstate.last_qualified_date
    if last == ldate:
        return

    if last is None:
        hstate.rhythm_streak_days = 1
        hstate.markov_state = "current"
    else:
        gap = (ldate - last).days
        if gap <= 0:
            return
        if gap == 1:
            hstate.rhythm_streak_days = int(hstate.rhythm_streak_days or 0) + 1
            hstate.markov_state = "current"
        elif gap == 2 and int(hstate.freeze_shields or 0) > 0:
            # Missed 1 day -> auto-consume 1 Freeze Shield & keep Rhythm intact!
            hstate.freeze_shields = max(0, int(hstate.freeze_shields or 0) - 1)
            hstate.rhythm_streak_days = int(hstate.rhythm_streak_days or 0) + 1
            hstate.markov_state = "current"
        else:
            prior = int(hstate.rhythm_streak_days or 0)
            if prior > 0 and gap <= 4:
                hstate.prior_streak_before_break = prior
                hstate.repair_eligible_until = now_utc + timedelta(hours=48)
            hstate.rhythm_streak_days = 1
            if gap <= 7:
                hstate.markov_state = "at_risk_wau"
            elif gap <= 28:
                hstate.markov_state = "reactivated"
            else:
                hstate.markov_state = "resurrected"

    hstate.last_qualified_date = ldate
    hstate.total_active_days = int(hstate.total_active_days or 0) + 1
    hstate.longest_streak_days = max(int(hstate.longest_streak_days or 0), int(hstate.rhythm_streak_days or 0))
    hstate.updated_at = now_utc


def record_habit_activity(
    db: Session,
    *,
    student: Student | None,
    event_type: str,
    goal_id: uuid.UUID | None = None,
    kc_id: uuid.UUID | None = None,
    count: int = 1,
    was_already_fresh_gold: bool = False,
    now: datetime | None = None,
) -> dict:
    """Record genuine epistemic progress toward Daily Quests, Rhythm Streak & Sparks (`DFA-GATE-ETHICS`)."""
    del goal_id, kc_id
    if student is None or is_harness_student_or_session(db, student=student):
        return {
            "quarantined": True,
            "sparks_awarded": 0,
            "quest_points_delta": 0,
            "rhythm_streak_days": 0,
            "freeze_shields": 0,
            "quests": _default_quests_json(),
        }

    now_utc = _utc(now)
    hstate = _get_or_create_habit_state(db, student, now_utc)
    ldate = _local_date(now_utc, hstate.timezone)
    dquest = _get_or_create_daily_quest(db, student.id, ldate, now_utc)
    quests = {k: dict(v) for k, v in (dquest.quests_json or _default_quests_json()).items()}

    # Anti-XP-Farming Lock: replaying a fresh Gold-Crown node (`RS_k >= 0.65`) awards 0 Sparks & 0 Quest progress.
    if was_already_fresh_gold:
        return {
            "quarantined": False,
            "sparks_awarded": 0,
            "quest_points_delta": 0,
            "rhythm_streak_days": int(hstate.rhythm_streak_days or 0),
            "freeze_shields": int(hstate.freeze_shields or 0),
            "quests": quests,
        }

    sparks_awarded = 0
    points_delta = 0

    if event_type == "warmup_pass":
        b = quests["bronze"]
        b["progress"] = min(b["target"], int(b.get("progress") or 0) + 2)
    elif event_type == "substep_sealed":
        b = quests["bronze"]
        b["progress"] = min(b["target"], int(b.get("progress") or 0) + max(1, count))
    elif event_type == "stage_complete":
        b = quests["bronze"]
        b["progress"] = min(b["target"], int(b.get("progress") or 0) + 2)
        s = quests["silver"]
        s["progress"] = min(s["target"], int(s.get("progress") or 0) + 1)
    elif event_type == "biomarker_unlock":
        g = quests["gold"]
        g["progress"] = min(g["target"], int(g.get("progress") or 0) + 1)

    for key in ("bronze", "silver", "gold"):
        q = quests[key]
        if not q.get("completed") and int(q.get("progress") or 0) >= int(q.get("target") or 1):
            q["completed"] = True
            reward = int(q.get("sparks") or 10)
            sparks_awarded += reward
            points_delta += 1

    # Epistemic floor for qualifying a Rhythm Day: Bronze or Silver completed!
    if quests["bronze"]["completed"] or quests["silver"]["completed"]:
        _qualify_day_if_needed(hstate, ldate, now_utc)

    if sparks_awarded > 0:
        hstate.sparks_balance = int(hstate.sparks_balance or 0) + sparks_awarded
        month_key = ldate.strftime("%Y-%m")
        mb = dict(hstate.monthly_badges or {})
        mb[month_key] = int(mb.get(month_key) or 0) + points_delta
        hstate.monthly_badges = mb

    dquest.quests_json = quests
    dquest.quest_points_earned = int(dquest.quest_points_earned or 0) + points_delta
    if all(quests[k]["completed"] for k in ("bronze", "silver", "gold")):
        dquest.daily_done_celebrated = True
    dquest.updated_at = now_utc
    hstate.updated_at = now_utc
    db.flush()

    return {
        "quarantined": False,
        "sparks_awarded": sparks_awarded,
        "quest_points_delta": points_delta,
        "rhythm_streak_days": int(hstate.rhythm_streak_days or 0),
        "freeze_shields": int(hstate.freeze_shields or 0),
        "sparks_balance": int(hstate.sparks_balance or 0),
        "quests": quests,
    }


def plant_sleep_chest(
    db: Session,
    *,
    student: Student | None,
    goal_id: uuid.UUID,
    kc_id: uuid.UUID,
    now: datetime | None = None,
) -> SleepConsolidationChest | None:
    """Plant an overnight memory consolidation chest unlocking at 06:00 next local morning."""
    if student is None or is_harness_student_or_session(db, student=student):
        return None
    now_utc = _utc(now)
    hstate = _get_or_create_habit_state(db, student, now_utc)
    tz = _zone(hstate.timezone)
    local_now = now_utc.astimezone(tz)
    next_morning_local = datetime.combine(local_now.date() + timedelta(days=1), time(6, 0), tzinfo=tz)
    unlocks_utc = next_morning_local.astimezone(timezone.utc)
    expires_utc = unlocks_utc + timedelta(hours=18)

    existing = db.scalar(
        select(SleepConsolidationChest).where(
            SleepConsolidationChest.student_id == student.id,
            SleepConsolidationChest.kc_id == kc_id,
            SleepConsolidationChest.status.in_(["maturing", "ready"]),
        )
    )
    if existing is not None:
        return existing

    chest = SleepConsolidationChest(
        student_id=student.id,
        goal_id=goal_id,
        kc_id=kc_id,
        status="maturing",
        unlocks_at=unlocks_utc,
        expires_at=expires_utc,
        created_at=now_utc,
    )
    db.add(chest)
    db.flush()
    return chest


def get_habit_summary(db: Session, student: Student, *, now: datetime | None = None) -> dict:
    """Return full learner habit state, 3 Daily Quests, Sleep Chests & Days 1-7 Clean Mode flag."""
    if is_harness_student_or_session(db, student=student):
        return {
            "student_id": str(student.id),
            "markov_state": "new",
            "rhythm_streak_days": 0,
            "longest_streak_days": 0,
            "total_active_days": 0,
            "days_1_to_7_clean_mode": True,
            "freeze_shields": 2,
            "repair_eligible": False,
            "sparks_balance": 0,
            "quests": _default_quests_json(),
            "daily_workout_complete": False,
            "ready_sleep_chests": [],
            "unlocked_cosmetics": [],
            "monthly_quest_points": 0,
            "workshop_catalog": list(WORKSHOP_CATALOG),
            "household_coop": None,
        }

    now_utc = _utc(now)
    hstate = _get_or_create_habit_state(db, student, now_utc)
    ldate = _local_date(now_utc, hstate.timezone)
    dquest = _get_or_create_daily_quest(db, student.id, ldate, now_utc)
    ready_chests = _refresh_sleep_chests(db, student.id, now_utc)

    # Check if learner missed days without qualifying yet today so UI can proactively offer 48h Repair!
    repair_eligible = False
    last = hstate.last_qualified_date
    if hstate.repair_eligible_until is not None and _utc(hstate.repair_eligible_until) > now_utc:
        repair_eligible = True
    elif last is not None and (ldate - last).days >= 2 and int(hstate.freeze_shields or 0) == 0 and int(hstate.rhythm_streak_days or 0) > 0:
        hstate.prior_streak_before_break = int(hstate.rhythm_streak_days or 0)
        hstate.repair_eligible_until = now_utc + timedelta(hours=48)
        repair_eligible = True
        db.flush()

    kc_titles: dict[uuid.UUID, str] = {}
    if ready_chests:
        nodes = db.scalars(select(KcNode).where(KcNode.id.in_([c.kc_id for c in ready_chests]))).all()
        kc_titles = {n.id: n.title for n in nodes}

    quests = dquest.quests_json or _default_quests_json()
    clean_mode = int(hstate.total_active_days or 0) < 7
    daily_complete = (
        bool(quests.get("bronze", {}).get("completed"))
        if clean_mode
        else all(bool(quests.get(k, {}).get("completed")) for k in ("bronze", "silver"))
    )
    month_key = ldate.strftime("%Y-%m")
    month_pts = int((hstate.monthly_badges or {}).get(month_key) or 0)

    # Check if student belongs to a parent with an active Household Sibling Co-Op Quest
    coop_payload = None
    ps_link = db.scalar(select(ParentStudent).where(ParentStudent.student_id == student.id))
    if ps_link is not None:
        parent = db.get(Parent, ps_link.parent_id)
        if parent is not None and isinstance(parent.household_coop_quest, dict) and parent.household_coop_quest.get("enabled"):
            coop_payload = compute_household_coop_summary(db, parent, now=now_utc)

    return {
        "student_id": str(student.id),
        "markov_state": hstate.markov_state,
        "rhythm_streak_days": int(hstate.rhythm_streak_days or 0),
        "longest_streak_days": int(hstate.longest_streak_days or 0),
        "total_active_days": int(hstate.total_active_days or 0),
        "days_1_to_7_clean_mode": clean_mode,
        "freeze_shields": int(hstate.freeze_shields or 0),
        "repair_eligible": repair_eligible,
        "sparks_balance": int(hstate.sparks_balance or 0),
        "quests": quests,
        "daily_workout_complete": daily_complete,
        "ready_sleep_chests": [
            {
                "id": str(c.id),
                "course_id": str(c.goal_id),
                "kc_id": str(c.kc_id),
                "title": kc_titles.get(c.kc_id, "Overnight Memory Chest"),
                "sparks_reward": SPARKS_SLEEP_CHEST,
                "expires_at": _utc(c.expires_at).isoformat(),
            }
            for c in ready_chests
        ],
        "unlocked_cosmetics": list(hstate.unlocked_cosmetics or []),
        "monthly_quest_points": month_pts,
        "workshop_catalog": list(WORKSHOP_CATALOG),
        "household_coop": coop_payload,
    }


def claim_sleep_chest(
    db: Session,
    *,
    student: Student,
    chest_id: uuid.UUID,
    now: datetime | None = None,
) -> dict:
    """Claim a `ready` Sleep-Consolidation Chest, boosting `SS_k` and awarding `2x` Sparks."""
    if is_harness_student_or_session(db, student=student):
        raise HTTPException(status_code=422, detail="Habit chests are only available for real learners.")
    now_utc = _utc(now)
    _refresh_sleep_chests(db, student.id, now_utc)
    chest = db.get(SleepConsolidationChest, chest_id)
    if chest is None or chest.student_id != student.id:
        raise HTTPException(status_code=404, detail="That memory chest was not found.")
    if chest.status != "ready":
        raise HTTPException(status_code=409, detail=f"That memory chest is currently {chest.status}.")

    chest.status = "claimed"
    chest.claimed_at = now_utc

    kstate = db.scalar(select(KcState).where(KcState.student_id == student.id, KcState.kc_id == chest.kc_id))
    if kstate is not None:
        kstate.stability = boosted_stability_on_warmup_pass(kstate.stability)
        kstate.last_practiced = now_utc

    hstate = _get_or_create_habit_state(db, student, now_utc)
    hstate.sparks_balance = int(hstate.sparks_balance or 0) + SPARKS_SLEEP_CHEST
    act = record_habit_activity(db, student=student, event_type="warmup_pass", now=now_utc)
    total_awarded = SPARKS_SLEEP_CHEST + int(act.get("sparks_awarded") or 0)
    db.flush()
    return {
        "chest_id": str(chest.id),
        "status": "claimed",
        "sparks_awarded": total_awarded,
        "sparks_balance": int(hstate.sparks_balance or 0),
        "rhythm_streak_days": int(hstate.rhythm_streak_days or 0),
    }


def repair_rhythm_streak(
    db: Session,
    *,
    student: Student,
    now: datetime | None = None,
) -> dict:
    """Zero-shame 48-hour Rhythm Streak restoration."""
    if is_harness_student_or_session(db, student=student):
        raise HTTPException(status_code=422, detail="Streak repair is only available for real learners.")
    now_utc = _utc(now)
    summary = get_habit_summary(db, student, now=now_utc)
    hstate = _get_or_create_habit_state(db, student, now_utc)
    if not summary["repair_eligible"] and hstate.prior_streak_before_break <= 0:
        raise HTTPException(status_code=409, detail="No streak repair is needed right now.")

    ldate = _local_date(now_utc, hstate.timezone)
    restored = max(int(hstate.prior_streak_before_break or 0), int(hstate.rhythm_streak_days or 0)) + 1
    hstate.rhythm_streak_days = restored
    hstate.longest_streak_days = max(int(hstate.longest_streak_days or 0), restored)
    hstate.prior_streak_before_break = 0
    hstate.repair_eligible_until = None
    hstate.last_qualified_date = ldate
    hstate.markov_state = "current"
    hstate.updated_at = now_utc
    db.flush()
    return {
        "repaired": True,
        "rhythm_streak_days": restored,
        "freeze_shields": int(hstate.freeze_shields or 0),
    }


def unlock_workshop_item(db: Session, *, student: Student, item_id: str) -> dict:
    """Spend Sparks in the Scholar Workshop on a Shield refill (`max 2`) or calm cosmetic."""
    if is_harness_student_or_session(db, student=student):
        raise HTTPException(status_code=422, detail="Scholar Workshop is only available for real learners.")
    item = next((entry for entry in WORKSHOP_CATALOG if entry["id"] == item_id), None)
    if item is None:
        raise HTTPException(status_code=404, detail="That workshop item does not exist.")
    now_utc = _utc()
    hstate = _get_or_create_habit_state(db, student, now_utc)
    cost = int(item["cost"])
    if int(hstate.sparks_balance or 0) < cost:
        raise HTTPException(status_code=422, detail="Keep completing Daily Quests to earn enough Sparks!")

    if item["kind"] == "shield":
        if int(hstate.freeze_shields or 0) >= 2:
            raise HTTPException(status_code=409, detail="Freeze Shields are already full (2/2)!")
        hstate.freeze_shields = min(2, int(hstate.freeze_shields or 0) + 1)
    else:
        cosmetics = list(hstate.unlocked_cosmetics or [])
        if item_id in cosmetics:
            raise HTTPException(status_code=409, detail="Already unlocked!")
        cosmetics.append(item_id)
        hstate.unlocked_cosmetics = cosmetics

    hstate.sparks_balance = int(hstate.sparks_balance or 0) - cost
    hstate.updated_at = now_utc
    db.flush()
    return {
        "unlocked": item_id,
        "sparks_balance": int(hstate.sparks_balance or 0),
        "freeze_shields": int(hstate.freeze_shields or 0),
        "unlocked_cosmetics": list(hstate.unlocked_cosmetics or []),
    }


def build_milestone_badge_for_digest(
    db: Session,
    *,
    student: Student,
    node_title: str,
    verdict: str,
) -> dict | None:
    """Build a parent dinner-table celebration prompt when a child hits a Rhythm or Gold Stage milestone."""
    hstate = db.get(LearnerHabitState, student.id)
    first_name = (student.display_name or "Your learner").strip().split()[0]
    streak = int(hstate.rhythm_streak_days or 0) if hstate is not None else 0
    if streak in {7, 14, 30, 60, 100}:
        return {
            "kind": f"rhythm_{streak}_day",
            "title": f"{streak}-Day Mastery Rhythm!",
            "dinner_prompt": f"High-five {first_name} at dinner — {streak} days of steady learning!",
        }
    if verdict == "known":
        return {
            "kind": "gold_stage_mastery",
            "title": f"Gold Crown: {node_title}",
            "dinner_prompt": f"Ask {first_name} at dinner: 'How would you explain {node_title} in your own words?'",
        }
    return None


def compute_household_coop_summary(
    db: Session,
    parent: Parent,
    *,
    now: datetime | None = None,
) -> dict:
    """Compute combined cooperative weekly quest progress across linked children (zero individual ranking)."""
    cfg = parent.household_coop_quest if isinstance(parent.household_coop_quest, dict) else {}
    enabled = bool(cfg.get("enabled", False))
    target = max(2, int(cfg.get("weekly_target") or 6))
    reward_note = str(cfg.get("reward_note") or "Shared family celebration!").strip()

    links = list(db.scalars(select(ParentStudent).where(ParentStudent.parent_id == parent.id)))
    child_ids = [lnk.student_id for lnk in links]
    now_utc = _utc(now)
    week_start = now_utc.date() - timedelta(days=6)

    combined_points = 0
    if child_ids:
        qrows = db.scalars(
            select(LearnerDailyQuest).where(
                LearnerDailyQuest.student_id.in_(child_ids),
                LearnerDailyQuest.local_date >= week_start,
            )
        ).all()
        combined_points = sum(int(r.quest_points_earned or 0) for r in qrows)

    return {
        "enabled": enabled,
        "weekly_target": target,
        "completed_units": combined_points,
        "goal_reached": combined_points >= target,
        "reward_note": reward_note,
        "team_member_count": len(child_ids),
    }


def configure_household_coop_quest(
    db: Session,
    parent: Parent,
    *,
    enabled: bool,
    weekly_target: int = 6,
    reward_note: str = "",
) -> dict:
    parent.household_coop_quest = {
        "enabled": bool(enabled),
        "weekly_target": max(2, min(30, int(weekly_target or 6))),
        "reward_note": str(reward_note or "").strip()[:160],
        "updated_at": _utc().isoformat(),
    }
    db.flush()
    return compute_household_coop_summary(db, parent)
