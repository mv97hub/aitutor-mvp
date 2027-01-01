"""Quiz me after a correct Basic pick, and What's next after a stated idea."""

from fastapi.testclient import TestClient

from app.item_cues import unfinished_goal_for_nudge
from app.item_loop import rewrite_child_cue_reply
from app.main import app
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz
from tests.test_item_loop import _check, _decide, _open, _ready, _speak, _turn

client = TestClient(app)

WW1_G1 = {
    "id": "g1",
    "text": "Explain how a shared German identity helped unite German states into the German Empire in 1871.",
    "child_text": "Explain how a shared German identity helped unite German states into the German Empire in 1871.",
    "priority": "core",
    "basic": "A shared German identity helped people support joining the German states into one empire in 1871.",
    "deeper": "Language, culture, and a shared past made separate German states look like parts of one nation, so unity gained support.",
    "expert": "A careful reader can ask whose German identity counted in 1871, and who was left outside that story of unity.",
}

WW1_G2 = {
    "id": "g2",
    "text": "Explain how some South Slavic nationalist demands could challenge Austro-Hungarian rule before 1914.",
    "child_text": "Explain how some South Slavic nationalist demands could challenge Austro-Hungarian rule before 1914.",
    "priority": "core",
    "basic": "Some South Slavic nationalists wanted more self-rule or unity, which challenged Austro-Hungarian control.",
    "deeper": "Demands for self-rule or a South Slavic union clashed with an empire that ruled many peoples from one centre.",
    "expert": "A careful reader can weigh whether those demands were a bid for rights, a threat to the empire, or both at once.",
}

WW1_G3 = {
    "id": "g3",
    "text": "Use a pre-1914 map and its political labels to explain how one example of nationalism could strengthen a state or encourage separatism.",
    "child_text": "Use a pre-1914 map and its political labels to explain how one example of nationalism could strengthen a state or encourage separatism.",
    "priority": "core",
    "basic": "A pre-1914 map can show one case where national identity either held a state together or pushed people to break away.",
    "deeper": "The map labels show where a people, a state, and a border did not match, and that mismatch can feed unity or separatism.",
}


def _ww1_spec() -> dict:
    return {"finish_depth": "deeper", "outcomes": [WW1_G1, WW1_G2, WW1_G3], "items": [WW1_G1, WW1_G2, WW1_G3]}


def _ww1_state() -> dict:
    return {
        "goals": {
            "g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"},
            "g2": {"depth_shown": 1, "level_shown": 1, "priority": "core"},
            "g3": {"depth_shown": 0, "level_shown": 0, "priority": "core"},
        },
        "finish_depth": "deeper",
        "last_recorded": [],
        "checks": {
            "chk_1": {
                "item_ids": ["g1"],
                "answered_seq": 2,
            }
        },
    }


def test_repeat_quiz_me_asks_the_same_follow_up_without_a_refusal() -> None:
    follow_up = "If that shared story had been weaker, what might have happened to support for unity?"
    first = rewrite_child_cue_reply(
        "Here is another check.",
        "Quiz me",
        [{"role": "assistant", "content": f"Right—that’s the Basic idea. {follow_up}"}],
        {
            "goals": {"g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"}},
            "finish_depth": "deeper",
            "last_intent": "check",
            "last_item_ids": ["g1"],
            "last_recorded": [],
        },
        _ww1_spec(),
        [],
    )
    assert first == follow_up
    second = rewrite_child_cue_reply(
        "Here is another check.",
        "Quiz me",
        [{"role": "assistant", "content": first}],
        {
            "goals": {"g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"}},
            "finish_depth": "deeper",
            "last_intent": "check",
            "last_item_ids": ["g1"],
            "last_recorded": [],
        },
        _ww1_spec(),
        [],
    )
    assert second == follow_up
    assert "not another quiz tap" not in second.casefold()
    assert "need a sentence from you" not in second.casefold()


def test_quiz_me_after_a_correct_basic_pick_asks_one_follow_up() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-quiz-follow-up")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the parts.", "qf-1", intent="check", item_id="g1")
        opened = _decide(
            session_id,
            "qf-1",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus"),
                "seen": {},
            },
        )
        check = opened["items"]["open_check"]
        picked = check["options"].index("The conditioned stimulus")
        _turn(session_id, "The conditioned stimulus", "qf-2", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
        marked = _decide(
            session_id,
            "qf-2",
            "That pick is right. If the bell keeps ringing and no food comes, what happens to the watering?",
            {
                "reply": "That pick is right. If the bell keeps ringing and no food comes, what happens to the watering?",
                "seen": {},
            },
        )
        assert marked["items"]["goals"][0]["depth_shown"] == "basic"
        asked = _turn(session_id, "Quiz me", "qf-3", intent="check", item_id="g1")
        prompt = asked["system_prompt"]
        assert "ask that same question in words" in prompt.casefold() or "follow-up question" in prompt.casefold()
        blocked = _decide(
            session_id,
            "qf-3",
            "Here is another check. Which sentence is best?",
            {
                "reply": "Here is another check. Which sentence is best?",
                "quick_check": {
                    **_check("g1", "recall", "Which sentence names the conditioned stimulus?", "The conditioned stimulus"),
                    "depth": "deeper",
                },
                "seen": {},
            },
        )
        assert "open_check" not in blocked["items"] or blocked["items"].get("open_check") in (None, {})
        assert "not another quiz tap" not in blocked["reply"].casefold()
        assert "need a sentence from you" not in blocked["reply"].casefold()
        assert "watering" in blocked["reply"].casefold() or "own words" in blocked["reply"].casefold() or "?" in blocked["reply"]
        again_turn = _turn(session_id, "Quiz me", "qf-4", intent="check", item_id="g1")
        again = _decide(
            session_id,
            "qf-4",
            "I need a sentence from you, not another quiz tap. In one sentence, say that idea in your own words?",
            {"reply": "I need a sentence from you, not another quiz tap. In one sentence, say that idea in your own words?", "seen": {}},
        )
        assert "not another quiz tap" not in again["reply"].casefold()
        assert "need a sentence from you" not in again["reply"].casefold()
        assert again["reply"].strip() == blocked["reply"].strip() or "?" in again["reply"]
        assert "open_check" not in again["items"] or again["items"].get("open_check") in (None, {})
        del again_turn
    finally:
        _wipe_zz()


def test_whats_next_moves_on_after_the_student_already_said_the_idea() -> None:
    spec = _ww1_spec()
    state = _ww1_state()
    messages = [
        {"seq": 1, "role": "assistant", "content": "Which idea best explains German unity?"},
        {"seq": 2, "role": "user", "content": "People who felt they shared a German identity supported joining the states into one empire."},
        {"seq": 3, "role": "assistant", "content": "Right. In your own words, how did shared language and a sense of the past make unity appealing?"},
        {"seq": 4, "role": "user", "content": "Same language and past made people want one country."},
        {"seq": 5, "role": "assistant", "content": "Exactly. How could a group asking to govern itself challenge the central ruler?"},
        {"seq": 6, "role": "user", "content": "What's next?"},
    ]
    unfinished = unfinished_goal_for_nudge(state, spec, messages)
    assert unfinished is not None
    assert unfinished["id"] == "g2"
    rewritten = rewrite_child_cue_reply(
        "Let's keep going.",
        "What's next?",
        messages,
        state,
        spec,
        [],
    )
    folded = rewritten.casefold()
    assert "south slavic" in folded
    assert "shared german identity helped unite" not in folded
    assert "?" in rewritten
    assert "missing piece" not in folded
    later = rewrite_child_cue_reply(
        "Let's keep going.",
        "What should we do next?",
        [
            *messages[:-1],
            {"seq": 6, "role": "assistant", "content": rewritten},
            {"seq": 7, "role": "user", "content": "They wanted one German country togethr."},
            {"seq": 8, "role": "assistant", "content": "Yes—the separate German states wanted one country together."},
            {"seq": 9, "role": "user", "content": "What should we do next?"},
        ],
        state,
        spec,
        [],
    )
    assert "south slavic" in later.casefold()
    assert "shared german identity helped unite" not in later.casefold()


def test_whats_next_still_asks_when_the_student_has_not_said_the_idea() -> None:
    spec = _ww1_spec()
    state = _ww1_state()
    messages = [
        {"seq": 1, "role": "assistant", "content": "Which idea best explains German unity?"},
        {"seq": 2, "role": "user", "content": "People who felt they shared a German identity supported joining the states into one empire."},
        {"seq": 3, "role": "assistant", "content": "Right. In one sentence, say that idea in your own words?"},
        {"seq": 4, "role": "user", "content": "What's next?"},
    ]
    unfinished = unfinished_goal_for_nudge(state, spec, messages)
    rewritten = rewrite_child_cue_reply(
        "Let's keep going.",
        "What's next?",
        messages,
        state,
        spec,
        [],
    )
    assert "in one sentence, say that idea in your own words" not in rewritten.casefold()
    assert "use a pre-1914 map and its political labels to explain how one example" not in rewritten.casefold()
    assert "?" in rewritten or "you can stop here" in rewritten.casefold()
    assert "missing piece" not in rewritten.casefold()
    del unfinished
