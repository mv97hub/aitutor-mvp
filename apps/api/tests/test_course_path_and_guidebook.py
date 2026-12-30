"""Phase P1 (DFA-04) E2E TDD tests: Course Path compiler, Unit Guidebook & DFA-GATE-SPOILER."""

from __future__ import annotations

import json
import uuid

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import KcEdge, KcGoal, KcNode, KcSession, KcState, Student

client = TestClient(app)

CANARY_TOKENS = [
    "CANARY_MCQ_EXPLANATION_SECRET_901",
    "CANARY_SOLO_EXPECTED_SECRET_902",
    "CANARY_FADED_STEP_SECRET_903",
    "CANARY_FLAW_DESC_SECRET_904",
    "CANARY_CORRECTED_VER_SECRET_905",
    "CANARY_VERBATIM_QUOTE_SECRET_906",
    "CANARY_EXPECTED_FACT_SECRET_907",
    "CANARY_WHY_RATIONALE_SECRET_908",
    "CANARY_TARGET_SYNTHESIS_SECRET_909",
    "CANARY_TRANSFER_EXPECTED_SECRET_910",
    "CANARY_BROKEN_KC_CODE_911",
    "CANARY_CENTRAL_IDEA_SECRET_912",
    "CANARY_ANALYSIS_SECRET_913",
]


def _seed_two_unit_all_blocks_course(db) -> tuple[Student, KcGoal, list[KcNode]]:
    suffix = uuid.uuid4().hex[:6]
    student = Student(slug=f"dfa04-{suffix}", display_name=f"DFA04 {suffix}", age=12)
    db.add(student)
    db.flush()

    n1 = KcNode(
        code=f"u0-c1-{suffix}",
        title="Energy Flow Basics",
        core_truth="Producers capture sunlight and convert it into chemical energy.",
        prerequisite_codes=[],
        misconceptions=[{"wrong_move": "Plants eat soil for energy", "broken_kc": "CANARY_BROKEN_KC_CODE_911"}],
        mastery_spec={
            "archetype": "conceptual_principle",
            "claims": [{"id": "c1", "statement": "Explain how producers capture solar energy", "skills": ["causes"]}],
            "target_level": 2,
            "skills": ["causes"],
        },
        blocks=[
            {
                "id": "b_cur",
                "type": "curiosity",
                "data": {
                    "phenomenon_hook": "A giant sequoia weighs 1,000 tons yet grows from a tiny seed.",
                    "prediction_question": "Where does most of a tree's mass come from?",
                    "wonder_branches": ["From air and sunlight", "From deep rock minerals"],
                },
            },
            {
                "id": "b_exp",
                "type": "explanation",
                "data": {
                    "block_title": "Photosynthesis Fuel",
                    "topics": [
                        {
                            "title": "Carbon & Light",
                            "explanation": "Leaves combine carbon dioxide and water using light energy.",
                            "examples_or_analogies": "Like a solar-powered bakery.",
                        }
                    ],
                    "summary_takeaway": "Sunlight powers sugar assembly.",
                },
            },
            {
                "id": "b_mcq",
                "type": "mcq",
                "data": {
                    "mode": "static",
                    "question_stem": "What provides the energy for photosynthesis?",
                    "choices": [
                        {"id": "a", "text": "Sunlight", "is_correct": True},
                        {"id": "b", "text": "Soil nitrogen", "is_correct": False},
                    ],
                    "correct_explanation": "CANARY_MCQ_EXPLANATION_SECRET_901",
                },
            },
        ],
    )

    n2 = KcNode(
        code=f"u0-c2-{suffix}",
        title="Calculating Trophic Efficiency",
        core_truth="Roughly 10% of energy transfers from one trophic level to the next.",
        prerequisite_codes=[n1.code],
        blocks=[
            {
                "id": "b_we",
                "type": "worked_example",
                "data": {
                    "problem_statement": "1,000 J of grass feeds grasshoppers, which feed frogs.",
                    "steps": [
                        "Step 1: Multiply 1,000 J by 0.10 to get 100 J in grasshoppers.",
                        "CANARY_FADED_STEP_SECRET_903",
                    ],
                    "faded_step_index": 1,
                    "solo_problem": "5,000 J of algae -> krill -> penguin.",
                    "solo_expected_answer": "CANARY_SOLO_EXPECTED_SECRET_902",
                },
            },
            {
                "id": "b_ret",
                "type": "retrieval_check",
                "data": {
                    "recall_prompt": "What fraction of energy transfers up one level?",
                    "expected_fact": "CANARY_EXPECTED_FACT_SECRET_907",
                    "elaborative_why_prompt": "Where does the rest go?",
                    "expected_why_rationale": "CANARY_WHY_RATIONALE_SECRET_908",
                },
            },
        ],
    )

    n2b = KcNode(
        code=f"u0-c2b-{suffix}",
        title="Energy Pyramid Goals",
        core_truth="Biomass decreases at higher trophic levels.",
        prerequisite_codes=[n2.code],
        blocks=[
            {
                "id": "b_tg",
                "type": "topic_goal",
                "data": {
                    "topic": "Biomass Pyramids",
                    "goal": "Explain why biomass shrinks up the food chain.",
                    "acceptance_criteria": "Mentions 10% energy loss as heat.",
                },
            }
        ],
    )

    n3 = KcNode(
        code=f"u1-c3-{suffix}",
        title="Debugging Food Web Claims",
        core_truth="Removing apex predators triggers trophic cascades.",
        prerequisite_codes=[n2b.code],
        blocks=[
            {
                "id": "b_flaw",
                "type": "spot_the_flaw",
                "data": {
                    "rookie_work": "Line 1: Wolves eat elk.\nLine 2: Removing wolves helps riverbanks grow more trees.",
                    "flaw_description": "CANARY_FLAW_DESC_SECRET_904",
                    "corrected_version": "CANARY_CORRECTED_VER_SECRET_905",
                },
            },
            {
                "id": "b_case",
                "type": "case_study",
                "data": {
                    "case_a": "Yellowstone with wolves",
                    "case_b": "Yellowstone without wolves",
                    "prediction_prompt": "Which has healthier willow trees?",
                    "invariant_principle": "Top-down regulation protects producers.",
                    "transfer_prompt": "Predict what happens when sea otters vanish from kelp forests.",
                    "transfer_expected": "CANARY_TRANSFER_EXPECTED_SECRET_910",
                },
            },
        ],
    )

    n4 = KcNode(
        code=f"u1-c4-{suffix}",
        title="Ecosystem Synthesis & Text Evidence",
        core_truth="Healthy ecosystems balance bottom-up energy and top-down regulation.",
        prerequisite_codes=[n3.code],
        mastery_spec={
            "archetype": "normative_synthesis",
            "claims": [{"id": "c4", "statement": "Synthesize trophic evidence across a field passage", "skills": ["evidence", "explaining"]}],
            "target_level": 3,
            "skills": ["evidence", "explaining"],
        },
        blocks=[
            {
                "id": "b_ela",
                "type": "passage_ela",
                "data": {
                    "passage_title": "Kelp Forest Field Notes",
                    "passage_text": "Sea otters dine on spiny sea urchins.\nWhen otters disappeared, urchins multiplied and mowed down the kelp forest.",
                    "central_idea_question": "What happened to the kelp forest?",
                    "expected_central_idea": "CANARY_CENTRAL_IDEA_SECRET_912",
                    "evidence_prompt": "Tap the sentence proving why kelp vanished.",
                    "verbatim_evidence_quotes": ["CANARY_VERBATIM_QUOTE_SECRET_906"],
                    "analysis_question": "Why are otters a keystone species?",
                    "expected_analysis": "CANARY_ANALYSIS_SECRET_913",
                },
            },
            {
                "id": "b_soc",
                "type": "socratic",
                "data": {
                    "central_dilemma": "Should humans reintroduce predators?",
                    "initial_probe": "What is your stance?",
                    "counterexamples": ["Ranchers worry about livestock"],
                    "target_synthesis": "CANARY_TARGET_SYNTHESIS_SECRET_909",
                },
            },
            {
                "id": "b_tb",
                "type": "teach_back",
                "data": {
                    "peer_persona_prompt": "Explain trophic cascades to Maya, a curious 5th grader.",
                    "required_concepts": ["predators", "herbivores", "plants"],
                    "peer_follow_up_question": "Wait, why do wolves change the river?",
                },
            },
        ],
    )

    nodes = [n1, n2, n2b, n3, n4]
    from tests.goals_helpers import goals_spec
    spec = goals_spec()
    for node in nodes:
        node.learning_spec = spec
        node.blocks = []
        db.add(node)
    db.flush()

    for idx in range(1, len(nodes)):
        db.add(KcEdge(from_kc=nodes[idx - 1].id, to_kc=nodes[idx].id, kind="prerequisite_of", weight=1.0))

    goal = KcGoal(
        code=f"dfa04-course-{suffix}",
        title="Living Ecosystems",
        description="Energy flow and trophic cascades.",
        audience="9-11",
        kind="mastery",
        target_kc_ids=[str(n.id) for n in nodes],
        blueprint={
            "outcomes": ["Understand energy flow", "Predict trophic cascades"],
            "units": [
                {
                    "title": "Unit 1: Solar Producers & Energy Pyramids",
                    "summary": "How energy enters and climbs food chains.",
                    "components": [
                        {"code": n1.code, "title": n1.title, "summary": "", "prerequisites": []},
                        {"code": n2.code, "title": n2.title, "summary": "", "prerequisites": [n1.code]},
                        {"code": n2b.code, "title": n2b.title, "summary": "", "prerequisites": [n2.code]},
                    ],
                },
                {
                    "title": "Unit 2: Trophic Cascades & Synthesis",
                    "summary": "How predators shape entire landscapes.",
                    "components": [
                        {"code": n3.code, "title": n3.title, "summary": "", "prerequisites": [n2b.code]},
                        {"code": n4.code, "title": n4.title, "summary": "", "prerequisites": [n3.code]},
                    ],
                },
            ],
        },
        ready=True,
    )
    db.add(goal)
    db.flush()

    # Mark n1 Gold independent (known, 0 reveals) and n2 Silver guided (fragile / 1 reveal)
    db.add(KcState(student_id=student.id, kc_id=n1.id, status="known", stability=1.0, result={"status": "known"}))
    db.add(KcState(student_id=student.id, kc_id=n2.id, status="fragile", stability=0.5, result={"status": "fragile"}))
    sess2 = KcSession(
        student_id=student.id,
        goal_id=goal.id,
        kc_id=n2.id,
        recipe="item_walk",
        step=2,
        status="completed",
        scoring_version=2,
        verdict="fragile",
        reveals=1,
        block_results=[
            {"id": "g1", "verdict": "fragile", "outcome": "passed", "with_help": True, "attempts": 3},
            {"id": "g2", "verdict": "known", "outcome": "passed", "passed_on_first_try": True, "attempts": 1},
        ],
    )
    db.add(sess2)
    db.commit()
    return student, goal, nodes


def test_course_path_groups_units_assigns_crowns_and_never_leaks_spoilers() -> None:
    db = SessionLocal()
    try:
        student, goal, nodes = _seed_two_unit_all_blocks_course(db)
        student_id = str(student.id)
        course_id = str(goal.id)
    finally:
        db.close()

    res = client.get(f"/kc/tutor/courses/{course_id}?student_id={student_id}")
    assert res.status_code == 200
    body = res.json()
    assert "path_units" in body, "Expected path_units in course progress response"
    path_units = body["path_units"]
    assert len(path_units) == 2

    u0, u1 = path_units[0], path_units[1]
    assert u0["title"] == "Unit 1: Solar Producers & Energy Pyramids"
    assert len(u0["can_do_statements"]) >= 1
    assert u0["guidebook"]["core_ideas"]
    assert u0["guidebook"]["explanation_cards"]
    assert u0["guidebook"]["watch_out_for"] == ["Plants eat soil for energy"]

    # Check crowns in Unit 0 (`pre_exam` + 2 concept stones)
    concept_stones_u0 = [s for s in u0["stones"] if s["stone_type"] in {"concept", "synthesis"}]
    assert concept_stones_u0[0]["crown_tier"] == "gold_independent"
    assert concept_stones_u0[1]["crown_tier"] == "silver_guided"

    # Check Unit 1: since n2 is fragile (settled? wait: n3 prereq requires known! So n3 is Locked -> jump_here_eligible True!)
    concept_stones_u1 = [s for s in u1["stones"] if s["stone_type"] in {"concept", "synthesis"}]
    assert concept_stones_u1[0]["child_status"] == "Locked"
    assert u1["jump_here_eligible"] is True
    assert concept_stones_u1[1]["stone_type"] == "synthesis"
    assert any(s["stone_type"] == "post_exam" for s in u1["stones"])

    # DFA-GATE-SPOILER: zero canary tokens anywhere in path_units (including guidebooks & stones)
    serialized_path = json.dumps(path_units)
    for token in CANARY_TOKENS:
        assert token not in serialized_path, f"Spoiler leak detected in path_units: {token}"
