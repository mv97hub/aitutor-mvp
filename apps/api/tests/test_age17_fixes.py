"""Age-17 recommendations 1, 4, and 7."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.database import SessionLocal
from app.harness import LOOP_STALE_SECONDS, add_starter_set, claim_chat, create_run, delete_run, get_run, resume_run, stall_run
from app.harness_checks import DEFAULT_LUNA_TOKEN_CEILING, stuck_question_ready
from app.item_cues import stuck_nudge_reply
from app.item_loop import rewrite_child_cue_reply
from app.models import HarnessChat, HarnessRun
from tests.goals_helpers import _wipe_zz
from tests.test_harness_goals import _ready

PHILOSOPHY_G1 = {
    "id": "g1",
    "text": "Identify the main question or claim in a short passage associated with Socrates, Plato, or Aristotle.",
    "child_text": "Identify the main question or claim in a short passage associated with Socrates, Plato, or Aristotle.",
    "priority": "core",
    "basic": "Point out what the passage is mainly asking or saying.",
    "deeper": "Separate the central question or claim from examples and smaller details.",
}


def test_a_new_run_stores_the_250000_ceiling_and_an_old_plan_keeps_100000() -> None:
    _wipe_zz()
    course_id, _node_id = _ready("zz-age17-ceiling")
    db = SessionLocal()
    old_id = None
    new_id = None
    try:
        personas = add_starter_set(db)
        old = HarnessRun(status="completed", plan={"luna_token_ceiling": 100_000, "chat_cap_cents": 40})
        db.add(old)
        db.flush()
        old_id = old.id
        created = create_run(
            db,
            {
                "course_ids": [course_id],
                "persona_ids": [str(personas[0]["id"])],
                "tutor_models": ["gpt-6-luna"],
                "iterations": 1,
            },
        )
        new_id = created["id"]
        db.commit()
        stored_old = get_run(db, old_id)
        stored_new = get_run(db, UUID(str(new_id)))
        assert stored_old["plan"]["luna_token_ceiling"] == 100_000
        assert stored_new["plan"]["luna_token_ceiling"] == 250_000
        assert DEFAULT_LUNA_TOKEN_CEILING == 250_000
    finally:
        if new_id is not None:
            delete_run(db, UUID(str(new_id)))
        if old_id is not None:
            leftover = db.get(HarnessRun, old_id)
            if leftover is not None:
                db.delete(leftover)
        db.commit()
        db.close()
        _wipe_zz()


def test_whats_next_names_the_philosophy_gap_in_ordinary_words() -> None:
    basic = stuck_nudge_reply(
        {
            "id": "g1",
            "label": PHILOSOPHY_G1["text"],
            "child_text": PHILOSOPHY_G1["child_text"],
            "shown": 1,
            "goal": PHILOSOPHY_G1,
        }
    )
    working = stuck_nudge_reply(
        {
            "id": "g1",
            "label": PHILOSOPHY_G1["text"],
            "child_text": PHILOSOPHY_G1["child_text"],
            "shown": 0,
            "goal": PHILOSOPHY_G1,
        }
    )
    for reply in (basic, working):
        folded = reply.casefold()
        assert "missing piece" not in folded
        assert "missing piece is the missing piece" not in folded
        assert "missing piece of this goal" not in folded
        assert "basic picture of this goal" not in folded
        assert "quiz me" not in folded
        assert "?" in reply
        assert stuck_question_ready(reply) is True
        assert "in one sentence, say that idea in your own words" not in folded
    assert "central question or claim" in basic.casefold()
    assert "mainly asking or saying" in working.casefold()
    assert "justice is valuable" not in basic.casefold()
    rewritten = rewrite_child_cue_reply(
        "One goal is still open: Identify the main question or claim. The missing piece is the missing piece of this goal, in one sentence you can answer.",
        "What's next?",
        [{"role": "assistant", "content": "Say that idea in a sentence."}],
        {
            "goals": {"g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"}},
            "finish_depth": "deeper",
            "last_recorded": [],
        },
        {"finish_depth": "deeper", "outcomes": [PHILOSOPHY_G1]},
        [],
    )
    assert "missing piece of this goal" not in rewritten.casefold()
    assert "central question or claim" in rewritten.casefold()
    assert stuck_question_ready(rewritten) is True
    assert stuck_question_ready(
        "One goal is still open: Identify the main question. The missing piece is the missing piece of this goal, in one sentence you can answer. In one sentence, what is the missing piece of identify the main question?"
    ) is False


def test_a_correct_basic_pick_asks_for_one_sentence_not_another_quiz() -> None:
    reply = rewrite_child_cue_reply(
        "Nice—you spotted the passage’s main claim. In one sentence, what is the central question or claim, apart from the examples?",
        "Justice is valuable even without a reward.",
        [{"role": "assistant", "content": "Choose the main claim."}],
        {
            "goals": {"g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"}},
            "finish_depth": "deeper",
            "last_recorded": [{"what": "check", "result": "counted", "item_id": "g1"}],
        },
        {"finish_depth": "deeper", "outcomes": [PHILOSOPHY_G1]},
        [],
    )
    folded = reply.casefold()
    assert reply.count("?") == 1
    assert "quiz me" not in folded
    assert "missing piece of" not in folded
    assert "say that idea in one sentence" not in folded
    assert "central question or claim" in folded

    quiz = rewrite_child_cue_reply(
        "Here is another check.",
        "Quiz me",
        [{"role": "assistant", "content": reply}],
        {
            "goals": {"g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"}},
            "finish_depth": "deeper",
            "last_intent": "check",
            "last_item_ids": ["g1"],
            "last_recorded": [],
        },
        {"finish_depth": "deeper", "outcomes": [PHILOSOPHY_G1]},
        [],
    )
    folded_quiz = quiz.casefold()
    assert "not another quiz" not in folded_quiz
    assert "need a sentence from you" not in folded_quiz
    assert "central question or claim" in folded_quiz
    assert quiz.strip().endswith("?")
    assert "missing piece of" not in folded_quiz


def test_start_resume_requeues_a_stalled_run() -> None:
    with SessionLocal() as db:
        run = HarnessRun(
            status="running",
            totals={"loop_heartbeat_at": (datetime.now(timezone.utc) - timedelta(seconds=LOOP_STALE_SECONDS + 30)).isoformat()},
        )
        db.add(run)
        db.flush()
        claimed = HarnessChat(run_id=run.id, status="running", claim_generation=1)
        db.add(claimed)
        db.flush()
        shown = get_run(db, run.id)
        assert shown["status"] == "stalled"
        assert claim_chat(db, run.id) is None
        resumed = resume_run(db, run.id)
        assert resumed["status"] == "running"
        db.refresh(claimed)
        assert claimed.status == "queued"
        stalled = stall_run(db, run.id)
        assert stalled["status"] == "stalled"
        again = resume_run(db, run.id)
        assert again["status"] == "running"
