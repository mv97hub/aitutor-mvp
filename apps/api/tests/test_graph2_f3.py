"""Graph2 scores a finished goals lesson from counted evidence."""

from __future__ import annotations

import ast
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import delete, inspect, select

from app.database import SessionLocal, engine
from app.goals_shapes import SKILL_KEYS
from app.graph2 import build_judge_bundle, compose_tutor_note, three_gram_overlap, validate_judge_output
from app.graph2.signals import analyze_goals_close
from app.graph2.state import slow_ema_step
from app.main import app
from app.models import (
    HarnessChat,
    HarnessRun,
    KcSession,
    KcState,
    LearnerCourseState,
    Parent,
    SkillObservation,
    Student,
    StudentEducationalState,
)
from app.studio import DELETE_PASSWORD
from tests.goals_helpers import finish_goals_known, goals_speak, ready_one_lesson

client = TestClient(app)


def test_graph2_package_never_imports_prompt_loop_or_kc() -> None:
    graph2_dir = Path(__file__).resolve().parents[1] / "app" / "graph2"
    forbidden = {"app.kc_prompt", "app.kc_loop", "app.kc", "app.block_score", "kc_prompt", "kc_loop", "block_score"}
    py_files = sorted(graph2_dir.glob("*.py"))
    assert len(py_files) >= 5
    for path in py_files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name not in forbidden, f"{path.name} imported forbidden module {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert mod not in forbidden, f"{path.name} imported from forbidden module {mod}"


def test_migration_047_tables_and_columns_present() -> None:
    schema = inspect(engine)
    assert schema.has_table("student_educational_state")
    assert schema.has_table("learner_course_state")
    assert schema.has_table("skill_observation")
    sess_cols = {col["name"] for col in schema.get_columns("kc_sessions")}
    assert {"frozen_tutor_note", "close_end_card", "graph2_judge_status"} <= sess_cols


def _spec() -> dict:
    return {
        "archetype": "causal_systems",
        "claims": [
            {"id": "g1", "statement": "Name the four parts of classical conditioning.", "skills": ["evidence"]},
            {"id": "g2", "statement": "Explain how pairing makes a signal cause a response.", "skills": ["causes"]},
        ],
        "target_level": 2,
        "skills": ["evidence", "causes"],
    }


def test_empty_mastery_spec_and_unasked_skills_produce_no_updates() -> None:
    evidence = [
        {
            "status": "counted",
            "item_id": "g1",
            "kind": "own_words",
            "quote": "The bell is the conditioned stimulus after pairing.",
            "with_help": False,
            "message_seq": 2,
        }
    ]
    empty = analyze_goals_close(
        mastery_spec={},
        evidence=evidence,
        messages=[{"seq": 2, "role": "user", "content": evidence[0]["quote"]}],
        component_verdict="known",
    )
    assert empty.actionable is False
    assert empty.eligible_skills == {}
    assert empty.end_card is None

    scored = analyze_goals_close(
        mastery_spec=_spec(),
        evidence=evidence,
        messages=[{"seq": 2, "role": "user", "content": evidence[0]["quote"]}],
        component_verdict="known",
    )
    assert "evidence" in scored.eligible_skills
    assert "causes" not in scored.eligible_skills
    assert scored.end_card is not None
    assert scored.end_card["items"][0]["skill"] == "evidence"


def test_helped_evidence_caps_the_spoke_and_overlap_helpers_still_run() -> None:
    tutor_line = "Inflation happens when too much money chases too few goods in an economy"
    own_words = "Prices climb fast because everyone wants snacks that the store ran out of"
    assert three_gram_overlap(tutor_line, [tutor_line]) >= 0.65
    assert three_gram_overlap(own_words, [tutor_line]) < 0.20

    helped = analyze_goals_close(
        mastery_spec=_spec(),
        evidence=[
            {
                "status": "counted",
                "item_id": "g2",
                "kind": "own_words",
                "quote": "The signal causes watering after it is paired with food.",
                "with_help": True,
                "message_seq": 2,
            }
        ],
        messages=[{"seq": 2, "role": "user", "content": "The signal causes watering after it is paired with food."}],
        component_verdict="fragile",
    )
    assert helped.eligible_skills["causes"].cap == 0.20
    validated = validate_judge_output(
        {
            "grades": [{"skill": "causes", "grade": 3, "quote": "paired with food", "rationale": "Helped."}],
            "multi_perspective_synthesis": False,
        },
        helped.eligible_skills,
    )
    assert validated.grades[0].capped_y <= 0.20

    alpha0, s1 = slow_ema_step(0.50, 0, 1.0)
    assert abs(alpha0 - (1 / 3)) < 1e-5
    assert abs(s1 - (0.50 * (2 / 3) + 1.0 * (1 / 3))) < 1e-4
    _, after_reveal_low = slow_ema_step(0.15, 3, 0.20, revealed_or_giveaway=True)
    assert after_reveal_low <= 0.15


def test_digest_selects_strength_focus_misconception_with_no_numbers_or_radar() -> None:
    note = compose_tutor_note(
        skills_state={
            "evidence": {"score": 0.90, "count": 4},
            "perspectives": {"score": 0.35, "count": 3},
            "causes": {"score": 0.95, "count": 2},
            "transfer": {"score": 0.60, "count": 5},
        },
        next_component_skills=["evidence", "perspectives", "causes"],
        course_misconceptions=[{"text": "Confuses price level with inflation rate", "resolved": False}],
    )
    lines = note.splitlines()
    assert len(lines) == 3
    assert "Evidence is a strength:" in lines[0]
    assert "Focus on Perspectives:" in lines[1]
    assert "Confuses price level with inflation rate" in lines[2]
    assert "radar" not in note.lower()
    assert compose_tutor_note(
        skills_state={"evidence": {"score": 0.90, "count": 2}},
        next_component_skills=["evidence"],
        course_misconceptions=[],
    ) == ""


def _make_student(*, is_test: bool = False) -> Student:
    db = SessionLocal()
    try:
        uid = uuid.uuid4().hex[:8]
        row = Student(slug=f"zz-f3-{uid}", display_name=f"ZZ F3 Learner {uid}", age=11, is_test=is_test)
        db.add(row)
        db.commit()
        db.refresh(row)
        return row
    finally:
        db.close()


def _cleanup(student_id: uuid.UUID, course_id: str, parent_ids: list[str] = ()) -> None:
    client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
    db = SessionLocal()
    try:
        if parent_ids:
            db.execute(delete(Parent).where(Parent.id.in_([uuid.UUID(p) for p in parent_ids])))
        db.execute(delete(SkillObservation).where(SkillObservation.student_id == student_id))
        db.execute(delete(LearnerCourseState).where(LearnerCourseState.student_id == student_id))
        db.execute(delete(StudentEducationalState).where(StudentEducationalState.student_id == student_id))
        db.execute(delete(KcSession).where(KcSession.student_id == student_id))
        db.execute(delete(KcState).where(KcState.student_id == student_id))
        db.execute(delete(Student).where(Student.id == student_id))
        db.commit()
    finally:
        db.close()


def test_goals_close_judge_and_radar_stay_on_counted_evidence() -> None:
    student = _make_student()
    parent = client.post("/parents", json={"name": f"ZZ F3 Parent {uuid.uuid4().hex[:6]}"}).json()
    assert client.put(f"/parents/{parent['id']}/students", json={"student_ids": [str(student.id)]}).status_code == 200
    code = f"zz-f3-{uuid.uuid4().hex[:6]}"
    course_id, node_id = ready_one_lesson(code=code, title="ZZ F3 goals")
    try:
        radar = client.get(f"/kc/students/{student.id}/radar").json()
        assert [spoke["skill"] for spoke in radar["spokes"]] == list(SKILL_KEYS)
        assert all(spoke["hollow"] is True and spoke["score"] is None for spoke in radar["spokes"])

        for _ in range(3):
            opened = client.post(
                "/kc/tutor/sessions",
                json={"student_id": str(student.id), "course_id": course_id, "kc_id": node_id},
            )
            assert opened.status_code == 200, opened.text
            session_id = opened.json()["id"]
            closed = finish_goals_known(session_id)
            assert closed["status"] == "completed"
            prompt = client.post(f"/kc/tutor/sessions/{session_id}/graph2/judge-prompt")
            assert prompt.status_code == 200, prompt.text
            body = prompt.json()
            if body.get("skipped"):
                continue
            judged = client.post(
                f"/kc/tutor/sessions/{session_id}/graph2/judge-result",
                json={
                    "grades": [
                        {"skill": skill, "grade": 3, "quote": "conditioned stimulus", "rationale": "Named the parts."}
                        for skill in body["eligible_skills"]
                    ],
                    "multi_perspective_synthesis": False,
                },
            )
            assert judged.status_code == 200, judged.text
        after = client.get(f"/kc/students/{student.id}/radar").json()
        assert after == client.get(f"/parents/{parent['id']}/children/{student.id}/radar").json()
    finally:
        _cleanup(student.id, course_id, parent_ids=[parent["id"]])


def test_harness_child_never_writes_learner_state_or_observations() -> None:
    student = _make_student(is_test=True)
    code = f"zz-f3-har-{uuid.uuid4().hex[:6]}"
    course_id, node_id = ready_one_lesson(code=code, title="ZZ F3 harness")
    try:
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(student.id), "course_id": course_id, "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        finish_goals_known(opened.json()["id"])
        db = SessionLocal()
        try:
            assert db.get(StudentEducationalState, student.id) is None
            assert db.scalar(select(SkillObservation).where(SkillObservation.student_id == student.id)) is None
        finally:
            db.close()
    finally:
        _cleanup(student.id, course_id)


def test_judge_token_usage_kind_accepted() -> None:
    student = _make_student()
    code = f"zz-f3-tok-{uuid.uuid4().hex[:6]}"
    course_id, node_id = ready_one_lesson(code=code, title="ZZ F3 tokens")
    try:
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(student.id), "course_id": course_id, "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        saved = client.post(
            f"/kc/sessions/{opened.json()['id']}/token-usage",
            json={"kind": "judge", "model": "gpt-4.1", "input_tokens": 200, "output_tokens": 50, "cached_tokens": 0},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["kind"] == "judge"
    finally:
        _cleanup(student.id, course_id)
