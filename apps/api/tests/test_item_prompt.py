"""Tutor prompt for a goals lesson."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.item_prompt import tutor_response_schema
from app.main import app
from tests.test_item_creator import FIXTURE, OUTCOMES, _push, with_depth_lines
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz

client = TestClient(app)


def _strict(schema: object) -> None:
    if not isinstance(schema, dict):
        return
    if schema.get("type") == "object":
        assert schema.get("additionalProperties") is False
        properties = schema.get("properties") or {}
        assert set(schema.get("required") or []) == set(properties)
        for child in properties.values():
            _strict(child)
    if schema.get("type") == "array":
        _strict(schema.get("items"))
    for branch in schema.get("anyOf") or []:
        _strict(branch)
    assert "maxItems" not in schema


def _ready_goals() -> tuple[dict, str]:
    created = client.post(
        "/kc/courses",
        json={"code": "zz-item-prompt", "title": "ZZ item prompt", "audience": "12-14", "kind": "mastery", "lesson_format": "items"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    assert client.put(f"/kc/courses/{course_id}/outcomes", json={"outcomes": OUTCOMES}).status_code == 200
    node_id = _push(course_id, "zz-item-prompt-1", "Classical conditioning")
    spec = json.loads(FIXTURE.read_text())
    spec["key_items"] = [
        "Unconditioned stimulus and response",
        "Conditioned stimulus and response",
        "Pairing a signal with the unconditioned stimulus",
    ]
    spec = with_depth_lines(spec)
    stored = client.post(f"/kc/nodes/{node_id}/lesson", json={"result": spec})
    assert stored.status_code == 200, stored.text
    ready = client.post(f"/kc/courses/{course_id}/ready")
    assert ready.status_code == 200, ready.text
    return created.json(), node_id


def test_prompt_cache_prefix_schema_and_forbidden_words() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course, node_id = _ready_goals()
    try:
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(storm.id), "course_id": course["id"], "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        session_id = opened.json()["id"]
        assert client.post(f"/kc/tutor/sessions/{session_id}/speech", json={"content": "Hello. What do you already think?"}).status_code == 200
        first = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "I think the bell makes the dog hungry.", "turn_id": "t1", "revision": client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]},
        )
        assert first.status_code == 200, first.text
        decided = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "The bell starts as a signal that meant nothing.",
                "decision": "stay",
                "turn_id": "t1",
                "item_decision": {"reply": "The bell starts as a signal that meant nothing.", "seen": {}, "move": "explanation", "item_ids": ["g2"]},
            },
        )
        assert decided.status_code == 200, decided.text
        second = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "The food makes the dog salivate before any learning.", "turn_id": "t2", "revision": decided.json()["revision"]},
        )
        assert second.status_code == 200, second.text
        before = "This turn"
        assert first.json()["system_prompt"].split(before)[0] == second.json()["system_prompt"].split(before)[0]
        assert first.json()["response_schema"] == second.json()["response_schema"]
        schema = first.json()["response_schema"]
        assert list(schema["properties"])[0] == "reply"
        assert list(schema["required"])[0] == "reply"
        _strict(schema)
        assert "quick_check" not in schema["properties"]
        assert "diagram" not in schema["properties"]
        assert "check_review" not in schema["properties"]
        assert "seen" in schema["properties"]
        prompt = first.json()["system_prompt"]
        assert "Never say item, block, substep, rubric or scorer." in prompt
        assert "Never say an outcome is met" in prompt
        assert "The app draws the picture." in prompt
        assert "kind timeline" in prompt
        assert "kind bars" in prompt
        assert "kind ppc" in prompt
        assert "kind market" in prompt
        assert "kind adas" in prompt
        assert "kind map" in prompt
        built = tutor_response_schema(json.loads(Path(FIXTURE).read_text()))
        assert "seen" in built["properties"]
        assert list(built["properties"])[0] == "reply"
        assert "quick_check" not in built["properties"]
        check_schema = tutor_response_schema(json.loads(Path(FIXTURE).read_text()), intent="check")
        unused = check_schema["properties"]["quick_check"]["anyOf"][0]
        assert unused["properties"]["present"]["enum"] == [False]
        diagram_schema = tutor_response_schema(json.loads(Path(FIXTURE).read_text()), intent="show")
        kinds = {
            branch["properties"]["kind"]["enum"][0]
            for branch in diagram_schema["properties"]["diagram"]["anyOf"]
            if isinstance(branch, dict) and branch.get("type") == "object"
        }
        assert kinds == {"boxes", "compare", "timeline", "bars", "ppc", "market", "adas", "map"}
        assert "Fill seen before you write reply" not in prompt
        assert "Write reply first" in prompt
        assert "Drop empty scoring rows" in prompt
        assert "usual explanation" in prompt
    finally:
        _wipe_zz()


def _teach(prompt: str) -> str:
    return prompt.split("\n\nWhat to teach\n", 1)[1].split("\n\nThis turn\n", 1)[0]


def test_opening_prompt_lists_outcomes_and_key_items() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course, node_id = _ready_goals()
    try:
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(storm.id), "course_id": course["id"], "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        session_id = opened.json()["id"]
        prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert prompt.status_code == 200, prompt.text
        text = prompt.json()["system_prompt"]
        teach = _teach(text)
        spec = json.loads(FIXTURE.read_text())
        assert "Name the four parts of classical conditioning in an example." in teach
        assert "Explain how a signal that meant nothing comes to cause a response." in teach
        assert "Predict what happens when the signal keeps coming but the real thing never follows." in teach
        assert "Key item: Unconditioned stimulus and response" in teach
        assert "Key item: Conditioned stimulus and response" in teach
        assert "Finish depth: Deeper" in teach
        assert "Basic:" in teach
        assert "Deeper:" in teach
        assert "Expert:" in teach
        assert "Statement:" not in teach
        assert "Target:" not in teach
        assert "Course outcomes" not in text
        assert spec["outcomes"][0]["text"] in teach
        assert "name the component" in text
        assert "what success looks like here" in text
        assert "start with the Basic big picture and build to Deeper (explaining why and using the ideas)" in text
        assert "acknowledge it in plain human words" in text
        assert "Expert is reachable" in text
        assert "Recall can support Basic" in text
        assert "Deeper and Expert need understanding" in text
        assert "broader than the one before" in text
        assert "own words about that layer" not in text
        assert "ask how they want to start" in text
        this_turn = text.split("\n\nThis turn\n", 1)[1].split("\n\nWhat just happened\n", 1)[0]
        assert "Depth shown so far: Not yet" in this_turn
        assert "Finish depth for this component: Deeper" in this_turn
        assert text.startswith("Safety\n")
        assert "Notice -> Build -> Stretch" in text
        assert "Stealth Assessment" in text
        assert "Proactive Depth Pathway" in text
        assert "at most four" in text
        assert "Never say an outcome is met" in text
        assert prompt.json()["user_message"] == "Open the lesson."
        spoken = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={"content": "Hello. What do you already think?"},
        )
        assert spoken.status_code == 200, spoken.text
        asked = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "Quiz me on the parts.",
                "turn_id": "p1",
                "revision": client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"],
                "intent": "check",
                "item_id": "g1",
            },
        )
        assert asked.status_code == 200, asked.text
        opened_check = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "Here is a quick check.",
                "decision": "stay",
                "turn_id": "p1",
                "item_decision": {
                    "reply": "Here is a quick check.",
                    "quick_check": {
                        "present": True,
                        "item_ids": ["g1"],
                        "purpose": "recall",
                        "depth": "basic",
                        "question": "After training, what is the bell?",
                        "options": ["The conditioned stimulus", "Something else entirely", "A third option here"],
                        "answer_text": "The conditioned stimulus",
                        "why": "This option matches the lesson.",
                        "correct_index": 0,
                    },
                },
            },
        )
        assert opened_check.status_code == 200, opened_check.text
        check = opened_check.json()["items"]["open_check"]
        picked = check["options"].index("The conditioned stimulus")
        marked = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "The conditioned stimulus",
                "turn_id": "p2",
                "revision": opened_check.json()["revision"],
                "check_id": check["id"],
                "choice_index": picked,
                "sureness": "pretty_sure",
            },
        )
        assert marked.status_code == 200, marked.text
        assert "A depth just changed" in marked.json()["system_prompt"]
        saved = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "That check is marked.",
                "decision": "stay",
                "turn_id": "p2",
                "item_decision": {"reply": "That check is marked.", "seen": {}},
            },
        )
        assert saved.status_code == 200, saved.text
        later = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "What should I try next?",
                "turn_id": "p3",
                "revision": saved.json()["revision"],
            },
        )
        assert later.status_code == 200, later.text
        later_prompt = later.json()["system_prompt"]
        assert "A depth just changed" not in later_prompt
        assert "Do not offer another check" in later_prompt
        assert "Next layer to teach" in later_prompt
    finally:
        _wipe_zz()


def test_goals_prompt_cache_prefix_is_stable_across_memory_and_state_changes() -> None:
    from app.item_loop import new_item_state
    from app.item_prompt import build_tutor_prompt
    from app.models import KcGoal, KcNode, Student, TutorProfile

    spec = with_depth_lines(json.loads(FIXTURE.read_text()))
    spec["key_items"] = [
        "Unconditioned stimulus and response",
        "Conditioned stimulus and response",
    ]
    spec = with_depth_lines(spec)
    state_a = new_item_state(spec)
    state_b = new_item_state(spec)
    state_b["goals"]["g1"]["depth_shown"] = 1

    student = Student(
        display_name="Sam",
        age=13,
        reading_level="grade_level",
        interests="weather",
        child_profile={"grade_band": "6-8", "expression_style": "conversational"},
    )
    profile = TutorProfile(name="Coach")
    goal = KcGoal(title="Learning", audience="12-14", kind="mastery")
    node = KcNode(title="Classical conditioning", code="cc-1", learning_spec=spec)

    prompt_a = build_tutor_prompt(
        student=student,
        profile=profile,
        node=node,
        goal=goal,
        state=state_a,
        messages=[],
        pending_answer="What is a bell doing here?",
        safety={},
        frozen_tutor_note="",
        opening=False,
        notes=[],
        wonders=["Why do dogs drool at bells?"],
        spec=spec,
        remember=["Interest: Likes weather maps"],
    )["system_prompt"]
    prompt_b = build_tutor_prompt(
        student=student,
        profile=profile,
        node=node,
        goal=goal,
        state=state_b,
        messages=[],
        pending_answer="Now tell me why.",
        safety={},
        frozen_tutor_note="",
        opening=False,
        notes=["Step up to Deeper."],
        wonders=[],
        spec=spec,
        remember=["Interest: Likes weather maps", "Interest: Likes rockets"],
    )["system_prompt"]
    prefix_a, suffix_a = prompt_a.split("\n\nThis turn\n", 1)
    prefix_b, suffix_b = prompt_b.split("\n\nThis turn\n", 1)
    assert prefix_a == prefix_b
    assert prefix_a.startswith("Safety\n")
    assert "Interest: Likes weather maps" not in prefix_a
    assert "What you remember:" not in prefix_a
    assert "What you remember:" in suffix_a
    assert "Interest: Likes rockets" in suffix_b
    assert "Why do dogs drool at bells?" in suffix_a


def test_goals_prompt_adapts_opening_for_finish_depth_and_adult_audience() -> None:
    from app.item_loop import new_item_state
    from app.item_prompt import build_tutor_prompt
    from app.models import KcGoal, KcNode, Student, TutorProfile

    student = Student(
        display_name="Alex",
        age=32,
        reading_level="advanced",
        interests="economics",
        child_profile={"grade_band": "adult", "expression_style": "conversational"},
    )
    profile = TutorProfile(name="Mentor")
    goal = KcGoal(title="Behavioral Psychology", audience="18+", kind="mastery")

    for finish_depth, expected in (
        ("basic", "stop at the Basic (Big Picture) level to finish"),
        ("deeper", "start with the Basic big picture and build to Deeper (explaining why and using the ideas)"),
        ("expert", "all the way to Expert (testing limits, edge cases, and teaching the idea clearly)"),
    ):
        spec = with_depth_lines(json.loads(FIXTURE.read_text()))
        spec["finish_depth"] = finish_depth
        node = KcNode(title="Classical conditioning", code="cc-adult", learning_spec=spec)
        prompt = build_tutor_prompt(
            student=student,
            profile=profile,
            node=node,
            goal=goal,
            state=new_item_state(spec),
            messages=[],
            pending_answer="",
            safety={},
            frozen_tutor_note="",
            opening=True,
            spec=spec,
        )["system_prompt"]
        assert expected in prompt
        assert "Adult (18+)" in prompt
        assert "peer" in prompt.lower()
        assert "sidekick (none)" in prompt.lower()


def test_depth_targeted_check_and_almost_there_nudge_keep_cache_prefix_stable() -> None:
    from app.item_loop import new_item_state
    from app.item_prompt import build_tutor_prompt, pathway_summary
    from app.models import KcGoal, KcNode, Student, TutorProfile

    spec = with_depth_lines(json.loads(FIXTURE.read_text()))
    spec["finish_depth"] = "deeper"
    student = Student(
        display_name="Maya",
        age=14,
        reading_level="grade_level",
        interests="music",
        child_profile={"grade_band": "6-8", "expression_style": "conversational"},
    )
    profile = TutorProfile(name="Coach")
    goal = KcGoal(title="Learning", audience="12-14", kind="mastery")
    node = KcNode(title="Classical conditioning", code="cc-nudge", learning_spec=spec)

    # Baseline prompt
    base_state = new_item_state(spec)
    base_prompt = build_tutor_prompt(
        student=student,
        profile=profile,
        node=node,
        goal=goal,
        state=base_state,
        messages=[],
        pending_answer="Tell me more.",
        safety={},
        frozen_tutor_note="",
        opening=False,
        spec=spec,
    )["system_prompt"]
    base_prefix, _ = base_prompt.split("\n\nThis turn\n", 1)

    # 1. Depth-targeted quick check (adjacent Basic -> Deeper)
    check_state = new_item_state(spec)
    check_state["goals"]["g1"]["depth_shown"] = 1
    check_state["last_intent"] = "check"
    check_state["last_item_id"] = "g1"
    check_state["last_requested_depth"] = "deeper"
    pw_adj = pathway_summary(check_state, spec)
    assert pw_adj["requested"] is not None
    assert pw_adj["requested"]["requested"] == "deeper"
    assert pw_adj["early_tap"] is None
    check_prompt = build_tutor_prompt(
        student=student,
        profile=profile,
        node=node,
        goal=goal,
        state=check_state,
        messages=[],
        pending_answer="Test me with a Deeper challenge",
        safety={},
        frozen_tutor_note="",
        opening=False,
        intent="check",
        spec=spec,
    )["system_prompt"]
    check_prefix, check_suffix = check_prompt.split("\n\nThis turn\n", 1)
    assert check_prefix == base_prefix
    assert "Deeper (Why & Use) quick check" in check_suffix

    # 2. Early higher-pill check (Not yet -> Expert) triggers foundation check first
    early_check_state = new_item_state(spec)
    early_check_state["last_intent"] = "check"
    early_check_state["last_item_id"] = "g1"
    early_check_state["last_requested_depth"] = "expert"
    pw_early = pathway_summary(early_check_state, spec)
    assert pw_early["early_tap"] is not None
    assert pw_early["early_tap"]["foundation"] == "basic"

    # 3. Phase 3 private L2 "almost there" coaching nudge: capped Deeper, capped Expert, and too_short
    for nudge, last_rec, expected_cue in (
        (
            {"item_id": "g1", "kind": "capped", "shown_depth": "basic", "target_depth": "deeper"},
            [{"what": "own_words", "item_id": "g1", "result": "counted", "depth": "basic", "asked_depth": "deeper", "capped": True}],
            "captured the Basic big picture while aiming toward Deeper",
        ),
        (
            {"item_id": "g1", "kind": "capped", "shown_depth": "deeper", "target_depth": "expert"},
            [{"what": "own_words", "item_id": "g1", "result": "counted", "depth": "deeper", "asked_depth": "expert", "capped": True}],
            "showed solid Deeper understanding while aiming toward Expert",
        ),
        (
            {"item_id": "g1", "kind": "too_short", "target_depth": "deeper"},
            [{"what": "own_words", "item_id": "g1", "result": "rejected", "reason": "too_short", "asked_depth": "deeper"}],
            "previous reply was a brief start",
        ),
    ):
        nudge_state = new_item_state(spec)
        nudge_state["goals"]["g1"]["depth_shown"] = 1 if nudge.get("shown_depth") == "basic" else 2
        nudge_state["almost_there_nudge"] = nudge
        nudge_state["last_recorded"] = last_rec
        nudge_prompt = build_tutor_prompt(
            student=student,
            profile=profile,
            node=node,
            goal=goal,
            state=nudge_state,
            messages=[],
            pending_answer="Here is another try.",
            safety={},
            frozen_tutor_note="",
            opening=False,
            spec=spec,
        )["system_prompt"]
        nudge_prefix, nudge_suffix = nudge_prompt.split("\n\nThis turn\n", 1)
        assert nudge_prefix == base_prefix
        assert "Gentle follow-up cue:" in nudge_suffix
        assert expected_cue in nudge_suffix
        for forbidden in ("word floor", "checks_met", "capped", "scorer"):
            assert forbidden not in nudge_suffix.lower()

