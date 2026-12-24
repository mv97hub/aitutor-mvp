"""Goals drafting for the KC Course Creator. No live model call."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.item_creator import clean_goals_result, goals_bundle, goals_schema, repair_goals_draft
from app.item_spec import done_rule_of, spec_problems
from app.kc_pipeline import blueprint_bundle
from app.main import app
from tests.test_kc import _wipe_zz
from tests.test_kc_pipeline import _course
from tests.test_parent_courses import _lesson_draft
from tests.blocks_course import make_blocks_course

client = TestClient(app)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "items_classical_conditioning.json"
OUTCOMES = [
    {"id": "o1", "text": "Explain how classical conditioning produces a learned response."},
    {"id": "o2", "text": "Tell classical conditioning apart from operant conditioning in a new example."},
    {"id": "o3", "text": "Predict how a conditioned response weakens and returns."},
]


KEY_ITEMS = [
    "Unconditioned stimulus and response",
    "Conditioned stimulus and response",
    "Pairing a signal with the unconditioned stimulus",
]


def with_depth_lines(spec: dict) -> dict:
    """Fill Basic, Deeper, and Expert so a stored lesson can pass the ready check."""
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    if isinstance(rows, list):
        for item in rows:
            if not isinstance(item, dict):
                continue
            success = item.get("success") if isinstance(item.get("success"), dict) else {}
            line = str(success.get("line") or "").strip()
            if not str(item.get("basic") or "").strip():
                item["basic"] = line or "The high-level picture of this outcome is clear."
            if not str(item.get("deeper") or "").strip():
                item["deeper"] = "The child can say how the parts of this outcome cause the result."
            if not str(item.get("expert") or "").strip():
                item["expert"] = "The child can weigh two readings of this outcome a careful reader can defend."
    keys = spec.get("key_items")
    if isinstance(keys, list):
        filled = []
        for item in keys:
            if isinstance(item, dict):
                row = dict(item)
                text = str(row.get("text") or "")
            else:
                row = {"text": str(item)}
                text = str(item)
            if not str(row.get("basic") or "").strip():
                row["basic"] = f"The high-level picture of {text}."
            if not str(row.get("deeper") or "").strip():
                row["deeper"] = f"How {text} connects to the rest of the lesson."
            if not str(row.get("expert") or "").strip():
                row["expert"] = f"The limits of {text} and a second reading a careful reader can defend."
            filled.append(row)
        spec["key_items"] = filled
    return spec


def _spec() -> dict:
    spec = json.loads(FIXTURE.read_text())
    spec["key_items"] = list(KEY_ITEMS)
    return with_depth_lines(spec)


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


def test_goals_bundle_returns_the_three_keys_and_a_strict_schema() -> None:
    bundle = goals_bundle(
        course={"title": "Classical conditioning", "audience": "12-14", "brief": "A short brief."},
        node={"title": "The bell", "description": "Pavlov.", "prerequisites": [], "claims": []},
        outcomes=OUTCOMES,
        rule=done_rule_of({}),
        position="component 1 of 3",
        model="gpt-4.1",
    )
    assert set(bundle) >= {"system_prompt", "user_prompt", "schema"}
    assert "You write the outcomes and key items" in bundle["system_prompt"]
    assert "in the child's words" in bundle["system_prompt"]
    assert "Do not write course outcomes" in bundle["system_prompt"]
    assert "Do not write a fixed check" in bundle["system_prompt"]
    assert "one to three success checks" in bundle["system_prompt"]
    assert "Do not leave the checks empty" in bundle["system_prompt"]
    assert "The author can leave the checks for you to fill" not in bundle["system_prompt"]
    assert "Course outcomes:" not in bundle["system_prompt"]
    schema = goals_schema()
    _strict(schema)
    assert schema["properties"]["version"]["enum"] == [2]
    assert "outcomes" in schema["properties"]
    assert "key_items" in schema["properties"]
    assert "finish_depth" in schema["properties"]
    assert "items" not in schema["properties"]
    assert "fixed_check" not in schema["properties"]
    outcome = schema["properties"]["outcomes"]["items"]["properties"]
    assert "text" in outcome
    assert "depth" in outcome
    assert "basic" in outcome
    assert "deeper" in outcome
    assert "expert" in outcome
    assert "statement" not in outcome
    assert "child_text" not in outcome
    assert "outcome_ids" not in outcome
    assert "material" not in schema["properties"]
    key_item = schema["properties"]["key_items"]["items"]["properties"]
    assert "text" in key_item
    assert "basic" in key_item
    assert "Basic" in bundle["system_prompt"]
    assert "Deeper" in bundle["system_prompt"]
    assert "Expert" in bundle["system_prompt"]
    assert "age band" in bundle["system_prompt"]


def test_clean_goals_result_accepts_the_fixture_and_rejects_phase_one_failures() -> None:
    rule = done_rule_of({})
    stored = clean_goals_result(_spec(), OUTCOMES, rule)
    assert stored["outcomes"][0]["id"] == "g1"
    assert stored["version"] == 2
    cases = []
    two = _spec()
    two["items"] = two["items"][:2]
    cases.append(two)
    no_keys = _spec()
    no_keys["items"] = []
    no_keys["outcomes"] = []
    no_keys["key_items"] = []
    cases.append(no_keys)
    for spec in cases:
        try:
            clean_goals_result(spec, OUTCOMES, rule)
        except ValueError as exc:
            assert str(exc)
        else:
            raise AssertionError("a failing spec was accepted")
    version2 = convert_ready()
    stored_v2 = clean_goals_result(version2, [], rule)
    assert stored_v2["key_items"]
    assert "fixed_check" not in stored_v2


def test_a_goals_draft_repairs_skill_and_key_item_checks() -> None:
    rule = done_rule_of({})
    spec = _spec()
    spec["outcomes"] = spec.get("outcomes") or spec.get("items")
    spec["outcomes"][0]["skills"] = ["causes", "explaining", "evidence", "inquiry"]
    spec["outcomes"][0]["text"] = "Understand the four parts of classical conditioning in an example."
    spec["key_items"][0] = {
        "text": "x",
        "basic": "The high-level picture of pairing.",
        "deeper": "How pairing connects to the rest of the lesson.",
        "expert": "The limits of pairing and a second reading.",
    }
    spec["key_items"].append(
        {
            "text": "A very long key item that keeps going past the one hundred and twenty character limit so the draft check would otherwise stop the parent build.",
            "basic": "The high-level picture of the long item.",
            "deeper": "How the long item connects to the rest of the lesson.",
            "expert": "The limits of the long item and a second reading.",
        }
    )
    stored = clean_goals_result(spec, OUTCOMES, rule)
    assert stored["outcomes"][0]["skills"] == ["causes", "explaining", "evidence"]
    assert stored["outcomes"][0]["text"].startswith("Explain ")
    assert all(3 <= len(item["text"]) <= 120 for item in stored["key_items"])
    assert stored["outcomes"][0]["basic"]
    assert stored["outcomes"][0]["deeper"]
    assert stored["outcomes"][0]["expert"]
    assert stored["finish_depth"] in {"basic", "deeper", "expert"}
    repaired = repair_goals_draft(stored, rule)
    assert len(repaired["outcomes"][0]["skills"]) <= 3

    empty_checks = _spec()
    empty_checks["items"][0]["success"]["checks"] = []
    empty_checks["items"][1]["success"]["checks"] = []
    stored_checks = clean_goals_result(empty_checks, OUTCOMES, rule)
    assert 1 <= len(stored_checks["outcomes"][0]["success"]["checks"]) <= 3
    assert 1 <= len(stored_checks["outcomes"][1]["success"]["checks"]) <= 3
    assert spec_problems(stored_checks, OUTCOMES, rule) == []

    too_many = _spec()
    too_many["items"][0]["success"]["checks"] = [
        "The unconditioned stimulus is named.",
        "The conditioned stimulus is named.",
        "The unconditioned response is named.",
        "The conditioned response is named.",
    ]
    stored_many = clean_goals_result(too_many, OUTCOMES, rule)
    assert len(stored_many["outcomes"][0]["success"]["checks"]) == 3

    hand = _spec()
    hand["items"][0]["skills"] = ["causes", "explaining", "evidence", "inquiry"]
    problems = spec_problems(hand, OUTCOMES, rule)
    assert any("more than three thinking skills" in item for item in problems)
    hand_checks = _spec()
    hand_checks["items"][0]["success"]["checks"] = []
    check_problems = spec_problems(hand_checks, OUTCOMES, rule)
    assert any("one to three success checks" in item for item in check_problems)

    bad_check = _spec()
    bad_check["fixed_check"]["answer_index"] = 9
    stored_bad = clean_goals_result(bad_check, OUTCOMES, rule)
    assert "fixed_check" not in stored_bad
    assert spec_problems(stored_bad, OUTCOMES, rule) == []


def convert_ready() -> dict:
    from app.item_spec import convert_spec

    spec = convert_spec(_spec())
    spec.pop("fixed_check", None)
    return spec


def test_blueprint_prompt_stays_the_same_for_blocks_and_skips_course_outcomes_for_goals() -> None:
    before = blueprint_bundle(course=_course(), brief="A brief about triangles.", model="gpt-4.1")
    blocks = blueprint_bundle(
        course={**_course(), "lesson_format": "blocks"},
        brief="A brief about triangles.",
        model="gpt-4.1",
    )
    goals = blueprint_bundle(
        course={**_course(), "lesson_format": "items"},
        brief="A brief about triangles.",
        model="gpt-4.1",
    )
    assert blocks["user_prompt"] == before["user_prompt"] == "Plan the course blueprint."
    assert blocks["system_prompt"] == before["system_prompt"]
    assert goals["user_prompt"] == "Plan the course blueprint."
    assert "course outcomes" not in goals["user_prompt"].lower()
    assert "Do not return course outcomes" in goals["system_prompt"]
    assert "outcomes" not in goals["schema"]["required"]
    assert blocks["schema"]["required"] == ["units"]
    assert blocks["system_prompt"] == goals["system_prompt"]
    from app.kc_pipeline import assemble_blueprint
    from tests.test_kc_pipeline import _model_blueprint, _slug

    stored = assemble_blueprint(
        {"units": _model_blueprint(5)["units"]},
        bounds=(4, 6),
        taken=set(),
        make_code=_slug,
        require_outcomes=False,
    )
    assert stored["outcomes"] == []
    assert len(stored["units"]) >= 1


def _push(course_id: str, code: str, title: str) -> str:
    pushed = client.post(f"/kc/courses/{course_id}/push", json={"components": [{"code": code, "title": title}]})
    assert pushed.status_code == 200, pushed.text
    return pushed.json()["components"][0]["id"]


def test_store_lesson_on_a_goals_course_and_a_blocks_course() -> None:
    _wipe_zz()
    goals = client.post(
        "/kc/courses",
        json={"code": "zz-goals-lesson", "title": "ZZ goals lesson", "audience": "12-14", "kind": "mastery", "lesson_format": "items"},
    )
    assert goals.status_code == 200, goals.text
    goals_id = goals.json()["id"]
    blocks = make_blocks_course(code="zz-blocks-lesson", title="ZZ blocks lesson", audience="12-14", kind="mastery")
    assert blocks.status_code == 200, blocks.text
    try:
        saved_outcomes = client.put(f"/kc/courses/{goals_id}/outcomes", json={"outcomes": OUTCOMES})
        assert saved_outcomes.status_code == 200, saved_outcomes.text
        five = OUTCOMES + [
            {"id": "o4", "text": "Give one classroom example of pairing."},
            {"id": "o5", "text": "Say what happens when the pairing stops."},
        ]
        assert client.put(f"/kc/courses/{goals_id}/outcomes", json={"outcomes": five}).status_code == 200
        trimmed = client.put(f"/kc/courses/{goals_id}/outcomes", json={"outcomes": OUTCOMES})
        assert trimmed.status_code == 200, trimmed.text
        assert [item["id"] for item in trimmed.json()["outcomes"]] == ["o1", "o2", "o3"]
        node_id = _push(goals_id, "zz-goals-lesson-1", "Classical conditioning")
        draft = _spec()
        draft["items"][0]["success"]["checks"] = []
        draft["items"][1]["success"]["checks"] = []
        stored = client.post(f"/kc/nodes/{node_id}/lesson", json={"result": draft})
        assert stored.status_code == 200, stored.text
        assert stored.json()["written"] is True
        detail = client.get(f"/kc/nodes/{node_id}").json()
        assert detail["learning_spec"]["outcomes"][0]["id"] == "g1"
        assert detail["learning_spec"]["items"][0]["id"] == "g1"
        assert 1 <= len(detail["learning_spec"]["outcomes"][0]["success"]["checks"]) <= 3
        assert 1 <= len(detail["learning_spec"]["outcomes"][1]["success"]["checks"]) <= 3
        assert detail["blocks"] == []
        from app.database import SessionLocal
        from app.models import KcNode
        from uuid import UUID

        db = SessionLocal()
        try:
            node = db.get(KcNode, UUID(node_id))
            assert node is not None
            assert [claim["id"] for claim in node.mastery_spec["claims"]] == ["g1", "g2", "g3"]
        finally:
            db.close()

        block_node = _push(blocks.json()["id"], "zz-blocks-lesson-1", "The river")
        clean = client.post(f"/kc/nodes/{block_node}/lesson", json={"result": _spec()})
        assert clean.status_code == 200, clean.text
        assert clean.json()["written"] is True
        block_detail = client.get(f"/kc/nodes/{block_node}").json()
        assert block_detail["blocks"] == []
        assert block_detail["learning_spec"]["outcomes"]
    finally:
        _wipe_zz()


def test_a_goals_course_with_no_course_outcomes_can_be_marked_ready() -> None:
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={"code": "zz-goals-ready", "title": "ZZ goals ready", "audience": "12-14", "kind": "mastery", "lesson_format": "items"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    try:
        node_id = _push(course_id, "zz-goals-ready-1", "Classical conditioning")
        spec = _spec()
        spec.pop("fixed_check", None)
        stored = client.put(f"/kc/nodes/{node_id}/learning-spec", json={"learning_spec": spec})
        assert stored.status_code == 200, stored.text
        assert stored.json()["problems"] == []
        ready = client.post(f"/kc/courses/{course_id}/ready")
        assert ready.status_code == 200, ready.text
        assert ready.json()["ready"] is True
        assert ready.json()["outcomes"] == []
        detail = client.get(f"/kc/nodes/{node_id}").json()
        stored_spec = detail["learning_spec"]
        assert stored_spec["finish_depth"] == "deeper"
        assert stored_spec["outcomes"][0]["basic"]
        assert stored_spec["outcomes"][0]["deeper"]
        assert stored_spec["outcomes"][0]["expert"]
        assert stored_spec["key_items"][0]["text"] == "Unconditioned stimulus and response"
        assert stored_spec["key_items"][0]["basic"]
        missing = _spec()
        missing["items"][0]["deeper"] = ""
        missing["items"][0]["expert"] = ""
        blocked = client.put(f"/kc/nodes/{node_id}/learning-spec", json={"learning_spec": missing})
        assert blocked.status_code == 200, blocked.text
        assert any("Deeper line" in item for item in blocked.json()["problems"])
        refused = client.post(f"/kc/courses/{course_id}/ready")
        assert refused.status_code == 422
    finally:
        _wipe_zz()


def test_finish_depth_defaults_and_distinct_fallbacks_including_18_plus() -> None:
    from app.item_spec import depth_subtitle, finish_depth_from_audience

    # Confirmed decision: 18+ and adult default to Deeper; university/college stays Expert.
    assert finish_depth_from_audience("6-8") == "basic"
    assert finish_depth_from_audience("9-11") == "basic"
    assert finish_depth_from_audience("12-14") == "deeper"
    assert finish_depth_from_audience("15-17") == "deeper"
    assert finish_depth_from_audience("18+") == "deeper"
    assert finish_depth_from_audience("adult") == "deeper"
    assert finish_depth_from_audience("university") == "expert"
    assert depth_subtitle("basic") == "Big Picture"
    assert depth_subtitle("deeper") == "Why & Use"
    assert depth_subtitle("expert") == "Limits & Teach"

    # Adult 18+ drafting bundle uses peer-level adult framing and Deeper default.
    adult_bundle = goals_bundle(
        course={"title": "Macroeconomics", "audience": "18+", "brief": "Adult practical economics."},
        node={"title": "Inflation", "code": "macro-1"},
        outcomes=[],
        rule=done_rule_of({"kind": "mastery"}),
        position="1 of 3",
        model="gpt-6-luna",
    )
    assert "Adult course (18+)" in adult_bundle["system_prompt"]
    assert "ages 12-14, 15-17, and 18+ -> deeper" in adult_bundle["system_prompt"]
    assert "Big Picture" in adult_bundle["system_prompt"]
    assert "Why & Use" in adult_bundle["system_prompt"]
    assert "Limits & Teach" in adult_bundle["system_prompt"]

    # repair_goals_draft fills distinct non-identical Basic / Deeper / Expert fallbacks when omitted.
    raw = {
        "question": "How does inflation change purchasing power?",
        "finish_depth": "deeper",
        "outcomes": [
            {
                "id": "g1",
                "text": "Explain how inflation lowers purchasing power.",
                "basic": "",
                "deeper": "",
                "expert": "",
            }
        ],
        "key_items": [{"text": "Purchasing power", "basic": "", "deeper": "", "expert": ""}],
    }
    repaired = repair_goals_draft(raw)
    out = repaired["outcomes"][0]
    assert out["basic"] != out["deeper"]
    assert out["deeper"] != out["expert"]
    assert out["basic"] != out["expert"]
    ki = repaired["key_items"][0]
    assert ki["basic"] != ki["deeper"]
    assert ki["deeper"] != ki["expert"]


def test_adult_18_plus_student_defaults_and_age_band() -> None:
    from app.engine.defaults import PROFILES, age_band_for
    from app.models import default_child_profile, grade_band_for_age

    assert age_band_for(17) == "15-17"
    assert age_band_for(18) == "18+"
    assert age_band_for(45) == "18+"
    assert "18+" in PROFILES
    assert grade_band_for_age(18) == "adult"
    assert grade_band_for_age(35) == "adult"
    profile = default_child_profile(35)
    assert profile["reading_level"] == "advanced"
    assert profile["expression_style"] == "conversational"


