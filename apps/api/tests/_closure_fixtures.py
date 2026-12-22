"""Realistic authored block fixtures and full-stack session helpers for closure testing.

Every block type in ``ALL_BLOCK_TYPES`` is represented with complete, valid
content (never empty stub choices or blank fields) so tests exercise the real
``open_session -> prompt_for -> apply_decision -> session_out`` pipeline.
"""

from __future__ import annotations

from copy import deepcopy
import uuid

from sqlalchemy import text

from app.database import SessionLocal, engine
from app.kc import apply_decision, open_session, prompt_for, record_speech, session_out
from app.models import ALL_BLOCK_TYPES, KcGoal, KcNode, Student


def cleanup_closure_rows(prefix: str = "cls-") -> None:
    """Remove temporary ``cls-*`` rows created by closure tests in FK order."""
    like_slug = f"{prefix}%"
    like_course = f"{prefix}course-%"
    like_node = f"{prefix}node-%"
    with engine.begin() as conn:
        for stmt in (
            "DELETE FROM kc_requirements WHERE session_id IN (SELECT id FROM kc_sessions WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s))",
            "DELETE FROM kc_visits WHERE session_id IN (SELECT id FROM kc_sessions WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s))",
            "DELETE FROM kc_turn_receipts WHERE session_id IN (SELECT id FROM kc_sessions WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s))",
            "DELETE FROM kc_messages WHERE session_id IN (SELECT id FROM kc_sessions WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s))",
            "DELETE FROM kc_model_prompts WHERE session_id IN (SELECT id FROM kc_sessions WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s))",
            "DELETE FROM skill_observation WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM parent_session_digests WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM sleep_consolidation_chests WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM learner_daily_quests WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM learner_habit_state WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM learner_course_state WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM student_educational_state WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM kc_sessions WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM kc_course_runs WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM kc_states WHERE student_id IN (SELECT id FROM students WHERE slug LIKE :s)",
            "DELETE FROM students WHERE slug LIKE :s",
            "DELETE FROM kc_goals WHERE code LIKE :g",
            "DELETE FROM kc_nodes WHERE code LIKE :n",
        ):
            conn.execute(text(stmt), {"s": like_slug, "g": like_course, "n": like_node})


def make_authored_block(btype: str, block_id: str | None = None) -> dict:
    """Return a realistic, fully authored block dict for ``btype``."""
    bid = block_id or f"blk_{btype}"
    fixtures: dict[str, dict] = {
        "curiosity": {
            "id": bid,
            "type": "curiosity",
            "data": {
                "phenomenon_hook": "Astronauts float on the ISS even though gravity is 90% as strong up there.",
                "prediction_question": "Why do you think astronauts float instead of falling straight down?",
                "bridge_to_unit": "They are falling around Earth as fast as the horizon curves away.",
                "wonder_branches": [
                    "Does the station move sideways super fast?",
                    "Is there air slowing them down in orbit?",
                ],
            },
        },
        "explanation": {
            "id": bid,
            "type": "explanation",
            "data": {
                "block_title": "How Fractions Work",
                "topics": [
                    {
                        "id": "top_denom",
                        "title": "Denominator",
                        "explanation": "The denominator is the bottom number and tells how many equal parts make one whole.",
                        "key_points": "Bottom number. Equal parts of the whole.",
                        "examples_or_analogies": "A pizza cut into 8 equal slices.",
                    },
                    {
                        "id": "top_num",
                        "title": "Numerator",
                        "explanation": "The numerator is the top number and counts how many of those equal parts we have.",
                        "key_points": "Top number. Parts we have.",
                        "examples_or_analogies": "3 out of 8 slices.",
                    },
                ],
                "summary_takeaway": "The denominator names the equal parts and the numerator counts how many we have.",
            },
        },
        "topic_goal": {
            "id": bid,
            "type": "topic_goal",
            "data": {
                "topic": "Photosynthesis",
                "goal": "Explain how plants use sunlight, water, and carbon dioxide to make sugar.",
                "acceptance_criteria": "Mentions sunlight, water, carbon dioxide, and making sugar or food.",
                "teaching_notes": "Focus on inputs and energy storage in leaves.",
            },
        },
        "mcq": {
            "id": bid,
            "type": "mcq",
            "data": {
                "mode": "static",
                "question_stem": "Which gas do plants absorb from the air during photosynthesis?",
                "choices": [
                    {"id": "A", "text": "Oxygen", "is_correct": False, "distractor_rationale": "Plants release oxygen."},
                    {"id": "B", "text": "Carbon dioxide", "is_correct": True, "distractor_rationale": ""},
                    {"id": "C", "text": "Helium", "is_correct": False, "distractor_rationale": "Inert noble gas."},
                    {"id": "D", "text": "Argon", "is_correct": False, "distractor_rationale": "Inert noble gas."},
                ],
                "correct_explanation": "Plants take in carbon dioxide through stomata to build glucose.",
            },
        },
        "case_study": {
            "id": bid,
            "type": "case_study",
            "data": {
                "case_a": "A heavy steel block sinks straight to the bottom of a pond.",
                "case_b": "A steel ship built from the exact same metal floats easily on the ocean.",
                "prediction_prompt": "Which object displaces more water relative to its weight, Case A or Case B?",
                "invariant_principle": "An object floats when its overall density is less than water because its hollow shape displaces enough water.",
                "transfer_prompt": "Why does a crumpled ball of clay sink while a clay boat floats?",
                "transfer_expected": "Shaping the clay into a boat traps air and lowers overall density below water.",
            },
        },
        "worked_example": {
            "id": bid,
            "type": "worked_example",
            "data": {
                "problem_statement": "Solve for x: 2x + 4 = 10",
                "steps": [
                    {"step_text": "Subtract 4 from both sides to isolate the 2x term: 2x = 6.", "is_faded": False},
                    {"step_text": "Divide both sides by 2 to find x = 3.", "is_faded": True},
                ],
                "faded_step_index": 1,
                "solo_problem": "Now solve for y: 3y + 5 = 14",
                "solo_expected_answer": "Subtract 5 to get 3y = 9, then divide by 3 to get y = 3.",
            },
        },
        "spot_the_flaw": {
            "id": bid,
            "type": "spot_the_flaw",
            "data": {
                "rookie_work": "Step 1: 2x + 4 = 10\nStep 2: 2x = 14\nStep 3: x = 7",
                "flaw_description": "In Step 2 they added 4 instead of subtracting 4 from both sides.",
                "underlying_misconception": "Performing the same operation instead of the inverse operation.",
                "corrected_version": "Subtract 4 from both sides to get 2x = 6, then divide by 2 to get x = 3.",
            },
        },
        "retrieval_check": {
            "id": bid,
            "type": "retrieval_check",
            "data": {
                "recall_prompt": "What part of the plant cell captures light energy for photosynthesis?",
                "expected_fact": "Chloroplasts containing chlorophyll capture sunlight.",
                "elaborative_why_prompt": "Why do leaves need chlorophyll instead of absorbing light with roots?",
                "expected_why_rationale": "Leaves face the sun and chlorophyll absorbs red and blue light to drive sugar making.",
            },
        },
        "passage_ela": {
            "id": bid,
            "type": "passage_ela",
            "data": {
                "passage_title": "The Lighthouse Keeper's Lantern",
                "passage_genre": "literary",
                "passage_text": (
                    "Every dusk, Mara climbed the spiral stairs before the fog rolled across the harbor. "
                    "Her brass lantern was scratched from twenty winters, yet its steady beam guided every fishing boat safely past the jagged reef. "
                    "When the town built an automated tower on the cliffs, Mara smiled and hung her lantern beside the dock."
                ),
                "central_idea_question": "What is the central idea of this passage?",
                "expected_central_idea": "Mara faithfully guided sailors through danger and welcomed the new tower with quiet pride.",
                "distractor_detail": "Her brass lantern was scratched.",
                "evidence_prompt": "Quote a detail from the passage that shows Mara's lantern kept sailors safe.",
                "verbatim_evidence_quotes": [
                    "its steady beam guided every fishing boat safely past the jagged reef",
                    "Mara climbed the spiral stairs before the fog rolled across the harbor",
                ],
                "analysis_focus": "inference",
                "analysis_question": "What can we infer about Mara's feelings when she smiled and hung her lantern by the dock?",
                "expected_analysis": "She feels proud of her service and accepts progress gracefully rather than feeling bitter.",
            },
        },
        "socratic": {
            "id": bid,
            "type": "socratic",
            "data": {
                "central_dilemma": "Should cities ban private cars from downtown streets?",
                "initial_probe": "What is your position on banning private cars downtown, and why?",
                "counterexamples": [
                    "What about people with mobility disabilities who cannot easily walk long distances?",
                    "How would small downtown shops receive heavy deliveries every morning?",
                ],
                "target_synthesis": "Car-free zones improve safety and air quality when paired with accessible transit and delivery windows.",
            },
        },
        "teach_back": {
            "id": bid,
            "type": "teach_back",
            "data": {
                "peer_persona_prompt": "Pretend I am your younger cousin who thinks heavy metal always sinks. Teach me how boats float!",
                "required_concepts": ["density", "displaced water"],
                "peer_follow_up_question": "Wait—if a steel boat fills up with water during a storm, why does it sink then?",
            },
        },
    }
    assert set(fixtures) == set(ALL_BLOCK_TYPES), "Fixture map must stay in sync with ALL_BLOCK_TYPES"
    return deepcopy(fixtures[btype])


def passing_answer_for(btype: str, substep: str, state: dict | None = None) -> str:
    """Return a realistic, substantive learner reply that satisfies ``(btype, substep)``."""
    st = state or {}
    if substep == "summary_check":
        return "No final questions — let's continue!"
    if btype == "curiosity":
        return "The station moves sideways so fast that as it falls, Earth curves away beneath it."
    if btype == "explanation":
        return "Got it - move on"
    if btype == "topic_goal":
        if substep == "explain":
            return "Got it - move on"
        return "Plants use sunlight, water, and carbon dioxide in their leaves to make sugar for energy."
    if btype == "mcq":
        if substep == "awaiting_why":
            return "Plants pull carbon dioxide from the air through stomata to build glucose molecules."
        return "B"
    if btype == "case_study":
        if substep == "predict":
            return "Case B"
        if substep == "contrast_and_rule":
            return "A hollow hull traps air so overall density stays lower than water and displaces enough water to float."
        return "Shaping clay into a boat traps air, lowers overall density below water, and displaces more water."
    if btype == "worked_example":
        if substep == "faded_step":
            return "Divide both sides by 2 so x equals 3 because division undoes multiplying by 2."
        return "Subtract 5 from both sides to get 3y equals 9, then divide both sides by 3 so y equals 3."
    if btype == "spot_the_flaw":
        return "In Step 2 they added 4 instead of subtracting 4; subtracting 4 gives 2x equals 6, so x equals 3."
    if btype == "retrieval_check":
        if substep == "recall":
            return "Chloroplasts containing chlorophyll capture sunlight for photosynthesis."
        return "Leaves face sunlight and chlorophyll absorbs light energy to drive sugar production."
    if btype == "passage_ela":
        if substep == "central_idea":
            return "Mara faithfully protected sailors with her lantern and welcomed the automated tower with quiet pride."
        if substep == "cite_evidence":
            return 'The passage says "its steady beam guided every fishing boat safely past the jagged reef."'
        return "She feels proud of her years keeping boats safe and accepts progress gracefully without bitterness."
    if btype == "socratic":
        if substep == "initial_thesis":
            return "Cities should restrict private cars downtown because cleaner air and safer streets help everyone."
        turn = int(st.get("probe_turns") or 0)
        if turn == 0:
            return "Cities should keep accessible shuttle vans and disability permits so people with mobility needs have full access."
        return "Shops can use early-morning delivery windows for trucks while keeping daytime streets pedestrian-friendly."
    if btype == "teach_back":
        if substep == "initial_explanation":
            return "A boat floats because its hollow shape lowers its overall density and pushes enough displaced water aside."
        return "Once water fills the hull, the trapped air disappears, so overall density becomes heavier than water and it sinks."
    raise AssertionError(f"Unhandled block/substep fixture: {(btype, substep)}")


def wrong_answer_for(btype: str, substep: str) -> str:
    """Return a clearly incorrect / give-up learner line for ``(btype, substep)``."""
    if btype == "mcq" and substep == "choice":
        return "A"
    return "I don't know"


def open_test_session(
    blocks: list[dict],
    *,
    fast_open: bool = False,
):
    """Create an isolated DB session, student, goal, node, and opened KcSession."""
    db = SessionLocal()
    suffix = uuid.uuid4().hex[:8]
    student = Student(slug=f"cls-{suffix}", display_name=f"Closure {suffix}", age=11)
    db.add(student)
    db.flush()

    node = KcNode(
        code=f"cls-node-{suffix}",
        title=f"Closure Test Node {suffix}",
        core_truth="Core truth for closure testing.",
        prerequisite_codes=[],
        blocks=deepcopy(blocks),
    )
    db.add(node)
    db.flush()

    goal = KcGoal(
        code=f"cls-course-{suffix}",
        title=f"Closure Course {suffix}",
        description="Automated block closure verification course.",
        audience="9-11",
        kind="mastery",
        target_kc_ids=[str(node.id)],
        ready=True,
    )
    db.add(goal)
    db.commit()

    session = open_session(db, student, goal, node, fast_open=fast_open)
    if not fast_open:
        record_speech(db, session, "Let's begin this step together!")
    db.commit()
    return db, student, goal, node, session


def drive_turn(
    db,
    session,
    *,
    answer: str,
    passed: bool,
    fast_open: bool,
    reply: str = "Thanks for working through that step.",
    block_complete: bool = False,
) -> tuple[dict, dict]:
    """Build the real prompt for ``answer`` and apply a matching model decision."""
    bundle = prompt_for(db, session, pending_answer=answer)
    decision_body = {
        "pending_answer": answer,
        "reply": reply,
        "decision": "advance" if passed else "stay",
        "substep_passed": passed,
        "block_complete": block_complete,
        "fast_open": fast_open,
    }
    out = apply_decision(db, session, decision_body)
    db.commit()
    return bundle, out
