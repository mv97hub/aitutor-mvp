"""The one catalog of block types: labels, authoring rules, field lists, and data schemas."""

from __future__ import annotations

BLOCK_LABELS: dict[str, str] = {
    "topic_goal": "Topic / Goal",
    "mcq": "Multiple Choice Question",
    "case_study": "Case Study / Contrasting Cases",
    "socratic": "Socratic Discussion",
    "curiosity": "Curiosity / Wonder Hook",
    "worked_example": "Worked Example + Faded Step",
    "spot_the_flaw": "Spot the Flaw / Buggy Rule",
    "teach_back": "Teach-Back / Feynman",
    "retrieval_check": "Retrieval & Elaborative Interrogation",
    "explanation": "Explanatory Walkthrough",
    "passage_ela": "ELA Reading Passage",
}

BLOCK_SHORT_LABELS: dict[str, str] = {
    "topic_goal": "Topic",
    "mcq": "MCQ",
    "case_study": "Case Study",
    "socratic": "Socratic",
    "curiosity": "Curiosity",
    "worked_example": "Worked Example",
    "spot_the_flaw": "Spot the Flaw",
    "teach_back": "Teach-Back",
    "retrieval_check": "Retrieval Check",
    "explanation": "Explanation",
    "passage_ela": "ELA Passage",
}

BLOCK_BANNER_LABELS = {
    "topic_goal": "Topic + Goal",
    "mcq": "Multiple choice",
    "case_study": "Case study",
    "socratic": "Socratic",
    "curiosity": "Curiosity",
    "worked_example": "Worked example",
    "spot_the_flaw": "Spot the flaw",
    "teach_back": "Teach back",
    "retrieval_check": "Retrieval check",
    "explanation": "Explanatory walkthrough",
    "passage_ela": "ELA reading passage",
}


PASSAGE_LENGTH_GUIDELINES = (
    "Grades 3-5 (ages 8-10): 1 to 2 paragraphs, about 100 to 180 words. "
    "Grades 6-8 (ages 11-14): 2 to 3 paragraphs, about 200 to 320 words. "
    "Grades 9-12 (ages 14-18): 3 to 4 paragraphs, about 320 to 450 words."
)


BLOCK_AUTHORING_RULES: dict[str, str] = {
    "topic_goal": (
        "- topic_goal (Topic / Goal): Provide topic (the single concept, step, or causal link to introduce), "
        "goal (what the learner must explain or justify in their own words), optional acceptance_criteria, "
        "and optional teaching_notes."
    ),
    "mcq": (
        "- mcq (Multiple Choice Question): mode is required, 'static' or 'dynamic'. "
        "Static requires question_stem and 2-5 choices ({ id, text, is_correct, optional distractor_rationale, "
        "optional misconception_code }) with exactly one is_correct true. correct_explanation is optional. "
        "Dynamic requires target_skill and distractor_guidance. difficulty ('foundation' | 'standard' | 'stretch'), "
        "num_choices (3-5), and stem_constraints are optional."
    ),
    "case_study": (
        "- case_study (Case Study / Contrasting Cases): Provide case_a, contrasting case_b, "
        "prediction_prompt, invariant_principle (the underlying rule), and optional transfer_prompt with transfer_expected."
    ),
    "socratic": (
        "- socratic (Socratic Discussion): Provide central_dilemma, initial_probe, "
        "1-3 counterexamples, and target_synthesis."
    ),
    "curiosity": (
        "- curiosity (Curiosity / Wonder Hook): Provide phenomenon_hook, prediction_question, "
        "bridge_to_unit, and optional wonder_branches."
    ),
    "worked_example": (
        "- worked_example (Worked Example + Faded Step): Provide problem_statement, "
        "2-6 steps ({ step_text required, rationale optional }), optional 0-based faded_step_index "
        "(the last step when omitted), solo_problem, and solo_expected_answer."
    ),
    "spot_the_flaw": (
        "- spot_the_flaw (Spot the Flaw / Buggy Rule): Provide rookie_work, flaw_description, "
        "underlying_misconception, and corrected_version."
    ),
    "teach_back": (
        "- teach_back (Teach-Back / Feynman Explanation): Provide peer_persona_prompt, "
        "1-4 required_concepts, and peer_follow_up_question."
    ),
    "retrieval_check": (
        "- retrieval_check (Retrieval & Elaborative Interrogation): Provide recall_prompt, "
        "expected_fact, elaborative_why_prompt, and expected_why_rationale."
    ),
    "explanation": (
        "- explanation (Explanatory Walkthrough): Provide 1 to 8 topics. Each topic needs id, title, "
        "and explanation. key_points and examples_or_analogies are optional. "
        "block_title and summary_takeaway are optional. Do not write a quiz, a correct answer, or a score."
    ),
    "passage_ela": (
        "- passage_ela (ELA Reading Passage): Provide passage_title (up to 160 characters), "
        "passage_genre (informational, literary, argumentative, or historical_primary; default informational), "
        "and passage_text (up to 4000 characters, keeping the blank line between paragraphs). "
        f"Scale passage_text to the course grade band. {PASSAGE_LENGTH_GUIDELINES} "
        "Substep central_idea needs central_idea_question, expected_central_idea, and distractor_detail "
        "(a true but minor detail from one paragraph). "
        "Substep cite_evidence needs evidence_prompt and verbatim_evidence_quotes, a list of 2 or 3 sentences "
        "copied verbatim from passage_text. For attribution-sensitive evidence give evidence_context "
        "with the speaker, listener and supported meaning; otherwise leave it null. "
        "Substep craft_or_inference needs analysis_focus (inference, vocab_in_context, "
        "author_purpose_structure, or evaluate_argument; default inference), analysis_question, and expected_analysis."
    ),
}


BLOCK_FIELDS: dict[str, tuple[tuple[str, str], ...]] = {
    "topic_goal": (
        ("topic", "Topic"),
        ("goal", "Goal"),
        ("acceptance_criteria", "Acceptance criteria"),
        ("teaching_notes", "Teaching notes"),
    ),
    "mcq": (
        ("mode", "Mode"),
        ("question_stem", "Question stem"),
        ("choices", "Choices"),
        ("correct_explanation", "Correct explanation"),
        ("target_skill", "Target skill"),
        ("difficulty", "Difficulty"),
        ("num_choices", "Number of choices"),
        ("distractor_guidance", "Distractor guidance"),
        ("stem_constraints", "Stem constraints"),
    ),
    "case_study": (
        ("case_a", "Case A"),
        ("case_b", "Case B"),
        ("prediction_prompt", "Prediction prompt"),
        ("invariant_principle", "Invariant principle"),
        ("transfer_prompt", "Transfer prompt"),
        ("transfer_expected", "Transfer expected"),
    ),
    "socratic": (
        ("central_dilemma", "Central dilemma"),
        ("initial_probe", "Opening probe"),
        ("counterexamples", "Counterexamples"),
        ("target_synthesis", "Target synthesis"),
    ),
    "curiosity": (
        ("phenomenon_hook", "Phenomenon hook"),
        ("prediction_question", "Prediction question"),
        ("bridge_to_unit", "Bridge to unit"),
        ("wonder_branches", "Wonder branches"),
    ),
    "worked_example": (
        ("problem_statement", "Problem statement"),
        ("steps", "Steps"),
        ("faded_step_index", "Faded step"),
        ("solo_problem", "Solo problem"),
        ("solo_expected_answer", "Solo expected answer"),
    ),
    "spot_the_flaw": (
        ("rookie_work", "Rookie work"),
        ("flaw_description", "Flaw description"),
        ("underlying_misconception", "Underlying misconception"),
        ("corrected_version", "Corrected version"),
    ),
    "teach_back": (
        ("peer_persona_prompt", "Peer prompt"),
        ("required_concepts", "Required concepts"),
        ("peer_follow_up_question", "Peer follow-up"),
    ),
    "retrieval_check": (
        ("recall_prompt", "Recall prompt"),
        ("expected_fact", "Expected fact"),
        ("elaborative_why_prompt", "Elaborative why prompt"),
        ("expected_why_rationale", "Expected why rationale"),
    ),
    "explanation": (
        ("block_title", "Block title"),
        ("topics", "Topics"),
        ("summary_takeaway", "Summary takeaway"),
    ),
    "passage_ela": (
        ("passage_title", "Passage title"),
        ("passage_genre", "Passage genre"),
        ("passage_text", "Passage text"),
        ("central_idea_question", "Central idea question"),
        ("expected_central_idea", "Expected central idea"),
        ("distractor_detail", "Distractor detail"),
        ("evidence_prompt", "Evidence prompt"),
        ("evidence_context", "Source attribution and meaning (optional)"),
        ("verbatim_evidence_quotes", "Verbatim evidence quotes"),
        ("analysis_focus", "Analysis focus"),
        ("analysis_question", "Analysis question"),
        ("expected_analysis", "Expected analysis"),
    ),
}


BLOCK_PLURAL_SHORT_LABELS: dict[str, str] = {
    "topic_goal": "Topics",
    "mcq": "MCQs",
    "case_study": "Case Studies",
    "socratic": "Socratic",
    "curiosity": "Curiosity",
    "worked_example": "Worked Examples",
    "spot_the_flaw": "Spot the Flaw",
    "teach_back": "Teach-Backs",
    "retrieval_check": "Retrieval Checks",
    "explanation": "Explanations",
    "passage_ela": "ELA Passages",
}


def block_summary_label(blocks: list[dict]) -> str:
    """Readable block summary pill (e.g. '1 Curiosity · 2 Topics · 1 Case Study · 1 MCQ')."""
    if not isinstance(blocks, list) or not blocks:
        return "No blocks yet"
    runs: list[tuple[str, int]] = []
    for item in blocks:
        if not isinstance(item, dict):
            continue
        btype = str(item.get("type") or "topic_goal").strip()
        if runs and runs[-1][0] == btype:
            runs[-1] = (btype, runs[-1][1] + 1)
        else:
            runs.append((btype, 1))
    if not runs:
        return "No blocks yet"
    parts: list[str] = []
    for btype, count in runs:
        label = (
            BLOCK_SHORT_LABELS.get(btype, btype)
            if count == 1
            else BLOCK_PLURAL_SHORT_LABELS.get(btype, f"{BLOCK_SHORT_LABELS.get(btype, btype)}s")
        )
        parts.append(f"{count} {label}")
    return " · ".join(parts)


from app.goals_shapes import BLOCK_DATA_SCHEMAS, SKILL_KEYS


ARCHETYPES: tuple[str, ...] = (
    "procedural_conceptual",
    "causal_systems",
    "textual_interpretive",
    "factual_terminological",
    "normative_synthesis",
)

ARCHETYPE_RECIPES: dict[str, tuple[str, ...]] = {
    "procedural_conceptual": ("curiosity", "explanation", "worked_example", "spot_the_flaw", "mcq"),
    "causal_systems": ("curiosity", "explanation", "case_study", "spot_the_flaw", "teach_back"),
    "textual_interpretive": ("curiosity", "passage_ela", "case_study", "socratic", "teach_back"),
    "factual_terminological": ("curiosity", "explanation", "mcq", "retrieval_check"),
    "normative_synthesis": ("case_study", "socratic", "teach_back"),
}


def recipe_block_types(archetype: str, allowed: list[str] | None = None) -> list[str]:
    """The recipe order, limited to the course's allowed block types."""
    recipe = ARCHETYPE_RECIPES.get(str(archetype or "").strip())
    if not recipe:
        return []
    if allowed is None:
        return list(recipe)
    allowed_set = {str(item or "").strip() for item in allowed}
    chosen: list[str] = []
    for kind in recipe:
        if kind in allowed_set and kind not in chosen:
            chosen.append(kind)
    return chosen
