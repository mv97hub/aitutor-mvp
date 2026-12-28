"""A stopped lesson loop is marked stalled, and leftover chats can continue."""

import uuid
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.harness import LOOP_STALE_SECONDS, claim_chat, get_run, resume_run, stall_run
from app.models import HarnessChat, HarnessRun


def test_a_silent_running_run_is_shown_stalled_and_resume_requeues_the_chats():
    with SessionLocal() as db:
        run = HarnessRun(
            status="running",
            totals={"loop_heartbeat_at": (datetime.now(timezone.utc) - timedelta(seconds=LOOP_STALE_SECONDS + 30)).isoformat()},
        )
        db.add(run)
        db.flush()
        queued = HarnessChat(run_id=run.id, status="queued")
        claimed = HarnessChat(run_id=run.id, status="running", claim_generation=1)
        db.add_all([queued, claimed])
        db.flush()
        shown = get_run(db, run.id)
        assert shown["status"] == "stalled"
        assert claim_chat(db, run.id) is None
        resumed = resume_run(db, run.id)
        assert resumed["status"] == "running"
        db.refresh(queued)
        db.refresh(claimed)
        assert queued.status == "queued"
        assert claimed.status == "queued"


def test_stall_run_marks_a_loop_that_left_chats_open():
    with SessionLocal() as db:
        run = HarnessRun(status="running")
        db.add(run)
        db.flush()
        chat = HarnessChat(run_id=run.id, status="queued")
        db.add(chat)
        db.flush()
        body = stall_run(db, run.id)
        assert body["status"] == "stalled"
        sibling = HarnessChat(run_id=run.id, status="queued")
        db.add(sibling)
        db.flush()
        assert claim_chat(db, run.id) is None
