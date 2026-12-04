"""Phase P2 (DFA-09) E2E TDD tests: Protected Rung-4 Gold-Crown Rigor Gate (DFA-GATE-RIGOR)."""

from __future__ import annotations

import uuid

from app.course_path import crown_tier_for_unit_row
from app.models import KcNode


def test_rung4_causal_component_requires_independent_unrevealed_synthesis_for_gold_crown() -> None:
    node = KcNode(
        id=uuid.uuid4(),
        code=f"dfa09-{uuid.uuid4().hex[:6]}",
        title="Why Seasons Change",
        core_truth="Earth's 23.5-degree axial tilt changes sunlight angle across the year.",
        mastery_spec={
            "archetype": "causal_systems",
            "claims": [{"id": "c1", "statement": "Explain how axial tilt causes seasonal sunlight differences", "skills": ["causes", "explaining"]}],
            "target_level": 3,
            "skills": ["causes", "explaining"],
        },
        blocks=[
            {"id": "b_mcq", "type": "mcq", "data": {"mode": "static"}},
            {"id": "b_tb", "type": "teach_back", "data": {"peer_persona_prompt": "Explain seasons to Leo."}},
        ],
    )

    # Case 1: Assisted on teach_back -> silver_guided (never gold_independent)
    assisted_row = {
        "status": "completed",
        "mastery": "known",
        "revealed_blocks_count": 0,
        "result": {
            "status": "known",
            "requirements": [
                {"key": "choice", "role": "assessed", "observation": "independent"},
                {"key": "initial_explanation", "role": "assessed", "observation": "assisted"},
            ],
        },
    }
    assert crown_tier_for_unit_row(assisted_row, node) == "silver_guided"

    # Case 2: Hit 3-gram overlap cap (parroting tutor words) -> silver_guided
    overlap_row = {
        "status": "completed",
        "mastery": "known",
        "revealed_blocks_count": 0,
        "result": {
            "status": "known",
            "overlap_capped": True,
            "requirements": [
                {"key": "choice", "role": "assessed", "observation": "independent"},
                {"key": "initial_explanation", "role": "assessed", "observation": "independent"},
            ],
        },
    }
    assert crown_tier_for_unit_row(overlap_row, node) == "silver_guided"

    # Case 3: Clean independent own-words synthesis across all assessed requirements -> gold_independent!
    gold_row = {
        "status": "completed",
        "mastery": "known",
        "revealed_blocks_count": 0,
        "block_details": [
            {"block_id": "b_mcq", "outcome": "passed", "revealed": False},
            {"block_id": "b_tb", "outcome": "passed", "revealed": False},
        ],
        "result": {
            "status": "known",
            "overlap_capped": False,
            "requirements": [
                {"key": "choice", "role": "assessed", "observation": "independent"},
                {"key": "initial_explanation", "role": "assessed", "observation": "independent"},
            ],
        },
    }
    assert crown_tier_for_unit_row(gold_row, node) == "gold_independent"
