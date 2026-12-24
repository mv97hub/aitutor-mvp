"""Phase P1 (DFA-05) E2E TDD tests: Unit-scoped 'JUMP HERE?' placement & surmise credit."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
from app.models import KcEdge, KcGoal, KcNode, KcState, LearnerCourseState, Student

client = TestClient(app)


def _seed_three_unit_chain(db, *, is_test_student: bool = False) -> tuple[Student, KcGoal, list[KcNode]]:
    suffix = uuid.uuid4().hex[:6]
    student = Student(
        slug=f"dfa05-{suffix}",
        display_name=f"DFA05 {suffix}",
        age=11,
        is_test=is_test_student,
    )
    db.add(student)
    db.flush()

    nodes: list[KcNode] = []
    for i in range(6):
        code = f"u{i // 2}-n{i}-{suffix}"
        prereq = [nodes[i - 1].code] if i > 0 else []
        node = KcNode(
            code=code,
            title=f"Stage {i + 1}",
            core_truth=f"Truth {i}",
            prerequisite_codes=prereq,
            blocks=[
                {
                    "id": f"blk_{i}",
                    "type": "mcq",
                    "data": {
                        "mode": "static",
                        "question_stem": f"Scenario question for Stage {i + 1}?",
                        "choices": [
                            {"id": "right", "text": f"Correct answer {i}", "is_correct": True},
                            {"id": "wrong", "text": f"Wrong trap {i}", "is_correct": False},
                        ],
                    },
                }
            ],
        )
        db.add(node)
        db.flush()
        nodes.append(node)

    for i in range(1, 6):
        db.add(KcEdge(from_kc=nodes[i - 1].id, to_kc=nodes[i].id, kind="prerequisite_of", weight=1.0))

    goal = KcGoal(
        code=f"dfa05-course-{suffix}",
        title="Three-Unit Chain",
        description="Unit jump test course",
        audience="9-11",
        kind="mastery",
        target_kc_ids=[str(n.id) for n in nodes],
        blueprint={
            "outcomes": ["Master all 3 units"],
            "units": [
                {
                    "title": "Unit 1",
                    "summary": "Basics",
                    "components": [
                        {"code": nodes[0].code, "title": nodes[0].title, "summary": "", "prerequisites": []},
                        {"code": nodes[1].code, "title": nodes[1].title, "summary": "", "prerequisites": [nodes[0].code]},
                    ],
                },
                {
                    "title": "Unit 2",
                    "summary": "Intermediate",
                    "components": [
                        {"code": nodes[2].code, "title": nodes[2].title, "summary": "", "prerequisites": [nodes[1].code]},
                        {"code": nodes[3].code, "title": nodes[3].title, "summary": "", "prerequisites": [nodes[2].code]},
                    ],
                },
                {
                    "title": "Unit 3",
                    "summary": "Advanced",
                    "components": [
                        {"code": nodes[4].code, "title": nodes[4].title, "summary": "", "prerequisites": [nodes[3].code]},
                        {"code": nodes[5].code, "title": nodes[5].title, "summary": "", "prerequisites": [nodes[4].code]},
                    ],
                },
            ],
        },
        ready=True,
    )
    db.add(goal)
    db.flush()

    if not is_test_student:
        # Learner already mastered n0 (course is already underway!)
        db.add(KcState(student_id=student.id, kc_id=nodes[0].id, status="known", stability=1.0, result={"status": "known"}))
    db.commit()
    return student, goal, nodes


def test_unit_jump_placement_unlocks_unit_in_at_most_3_probes() -> None:
    db = SessionLocal()
    try:
        student, goal, nodes = _seed_three_unit_chain(db)
        student_id = str(student.id)
        course_id = str(goal.id)
        ancestor_ids = {str(nodes[1].id), str(nodes[2].id), str(nodes[3].id)}
        entry_id = str(nodes[4].id)
        truths = {str(node.id): str(node.core_truth or node.title) for node in nodes}
    finally:
        db.close()

    start_res = client.post(
        f"/kc/tutor/courses/{course_id}/placement/unit/2/start",
        json={"student_id": student_id},
    )
    assert start_res.status_code == 200
    step = start_res.json()
    assert step["status"] == "in_progress"
    assert step["max_probes"] <= 3

    probes_seen = 0
    while step["status"] == "in_progress":
        probe = step["probe"]
        assert probe["kc_id"] in ancestor_ids, "Unit jump must only sample unmastered prerequisite ancestors"
        probes_seen += 1
        assert probes_seen <= 3
        ans_res = client.post(
            f"/kc/tutor/courses/{course_id}/placement/unit/2/answer",
            json={
                "student_id": student_id,
                "kc_id": probe["kc_id"],
                "answer": truths[probe["kc_id"]],
            },
        )
        assert ans_res.status_code == 200
        step = ans_res.json()

    assert step["status"] == "completed"
    assert step["unlocked"] is True

    # Verify DB states & course path unlock
    db = SessionLocal()
    try:
        for anc_str in ancestor_ids:
            row = db.scalar(
                select(KcState).where(
                    KcState.student_id == uuid.UUID(student_id),
                    KcState.kc_id == uuid.UUID(anc_str),
                )
            )
            assert row is not None and row.status == "known"
            assert float(row.stability or 0.0) >= 0.75
            assert (row.result or {}).get("source") == "unit_jump_surmise"
    finally:
        db.close()

    prog = client.get(f"/kc/tutor/courses/{course_id}?student_id={student_id}").json()
    u2_stones = [s for s in prog["path_units"][2]["stones"] if s["id"] == entry_id]
    assert u2_stones[0]["child_status"] == "Up Next"


def test_unit_jump_quarantines_harness_test_students() -> None:
    db = SessionLocal()
    try:
        student, goal, _nodes = _seed_three_unit_chain(db, is_test_student=True)
        student_id = str(student.id)
        course_id = str(goal.id)
    finally:
        db.close()

    res = client.post(
        f"/kc/tutor/courses/{course_id}/placement/unit/1/start",
        json={"student_id": student_id},
    )
    assert res.status_code == 422

    db = SessionLocal()
    try:
        lcs = db.scalar(select(LearnerCourseState).where(LearnerCourseState.student_id == uuid.UUID(student_id)))
        assert lcs is None
    finally:
        db.close()
