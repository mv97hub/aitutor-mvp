"""Material schemas, skill keys, and passage paragraphs the goals lesson still uses."""

from __future__ import annotations

def _object_schema(properties: dict) -> dict:
    """Strict structured output lists every property in required."""
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": list(properties),
    }


def _nullable(schema: dict) -> dict:
    """A catalog-optional field stays required and may be null."""
    spec = dict(schema)
    kind = spec.get("type")
    if isinstance(kind, str):
        spec["type"] = [kind, "null"]
    enum = spec.get("enum")
    if isinstance(enum, list) and None not in enum:
        spec["enum"] = [*enum, None]
    return spec


_STRING = {"type": "string"}


_NULLABLE_STRING = _nullable(_STRING)


_MCQ_CHOICE_SCHEMA = _object_schema(
    {
        "id": _STRING,
        "text": _STRING,
        "is_correct": {"type": "boolean"},
        "distractor_rationale": _NULLABLE_STRING,
        "misconception_code": _NULLABLE_STRING,
    },
)


_WORKED_STEP_SCHEMA = _object_schema(
    {"step_text": _STRING, "rationale": _NULLABLE_STRING},
)


_MCQ_STATIC_SCHEMA = _object_schema(
    {
        "mode": {"type": "string", "enum": ["static"]},
        "question_stem": _STRING,
        "choices": {"type": "array", "minItems": 2, "maxItems": 5, "items": _MCQ_CHOICE_SCHEMA},
        "correct_explanation": _NULLABLE_STRING,
    },
)


_MCQ_DYNAMIC_SCHEMA = _object_schema(
    {
        "mode": {"type": "string", "enum": ["dynamic"]},
        "target_skill": _STRING,
        "distractor_guidance": _STRING,
        "difficulty": _nullable({"type": "string", "enum": ["foundation", "standard", "stretch"]}),
        "num_choices": _nullable({"type": "integer", "minimum": 3, "maximum": 5}),
        "stem_constraints": _NULLABLE_STRING,
    },
)


# One data object per block type. Every property is required.
# Catalog-optional fields are nullable. Catalog-required fields are not.
BLOCK_DATA_SCHEMAS: dict[str, dict] = {
    "topic_goal": _object_schema(
        {
            "topic": _STRING,
            "goal": _STRING,
            "acceptance_criteria": _NULLABLE_STRING,
            "teaching_notes": _NULLABLE_STRING,
        },
    ),
    "mcq": {"anyOf": [_MCQ_STATIC_SCHEMA, _MCQ_DYNAMIC_SCHEMA]},
    "case_study": _object_schema(
        {
            "case_a": _STRING,
            "case_b": _STRING,
            "prediction_prompt": _STRING,
            "invariant_principle": _STRING,
            "transfer_prompt": _NULLABLE_STRING,
            "transfer_expected": _NULLABLE_STRING,
        },
    ),
    "socratic": _object_schema(
        {
            "central_dilemma": _STRING,
            "initial_probe": _STRING,
            "counterexamples": {"type": "array", "minItems": 1, "maxItems": 3, "items": _STRING},
            "target_synthesis": _STRING,
        },
    ),
    "curiosity": _object_schema(
        {
            "phenomenon_hook": _STRING,
            "prediction_question": _STRING,
            "bridge_to_unit": _STRING,
            "wonder_branches": _nullable({"type": "array", "maxItems": 3, "items": _STRING}),
        },
    ),
    "worked_example": _object_schema(
        {
            "problem_statement": _STRING,
            "steps": {"type": "array", "minItems": 2, "maxItems": 6, "items": _WORKED_STEP_SCHEMA},
            "faded_step_index": _nullable({"type": "integer", "minimum": 0}),
            "solo_problem": _STRING,
            "solo_expected_answer": _STRING,
        },
    ),
    "spot_the_flaw": _object_schema(
        {
            "rookie_work": _STRING,
            "flaw_description": _STRING,
            "underlying_misconception": _STRING,
            "corrected_version": _STRING,
        },
    ),
    "teach_back": _object_schema(
        {
            "peer_persona_prompt": _STRING,
            "required_concepts": {"type": "array", "minItems": 1, "maxItems": 4, "items": _STRING},
            "peer_follow_up_question": _STRING,
        },
    ),
    "retrieval_check": _object_schema(
        {
            "recall_prompt": _STRING,
            "expected_fact": _STRING,
            "elaborative_why_prompt": _STRING,
            "expected_why_rationale": _STRING,
        },
    ),
    "explanation": _object_schema(
        {
            "block_title": _NULLABLE_STRING,
            "topics": {
                "type": "array",
                "minItems": 1,
                "maxItems": 8,
                "items": _object_schema(
                    {
                        "id": _STRING,
                        "title": _STRING,
                        "explanation": _STRING,
                        "key_points": _NULLABLE_STRING,
                        "examples_or_analogies": _NULLABLE_STRING,
                    },
                ),
            },
            "summary_takeaway": _NULLABLE_STRING,
        },
    ),
    "passage_ela": _object_schema(
        {
            "passage_title": {"type": "string", "maxLength": 160},
            "passage_genre": {
                "type": "string",
                "enum": ["informational", "literary", "argumentative", "historical_primary"],
            },
            "passage_text": {"type": "string", "maxLength": 4000},
            "central_idea_question": _STRING,
            "expected_central_idea": _STRING,
            "distractor_detail": _STRING,
            "evidence_prompt": _STRING,
            "evidence_context": _NULLABLE_STRING,
            "verbatim_evidence_quotes": {
                "type": "array",
                "minItems": 2,
                "maxItems": 3,
                "items": _STRING,
            },
            "analysis_focus": {
                "type": "string",
                "enum": [
                    "inference",
                    "vocab_in_context",
                    "author_purpose_structure",
                    "evaluate_argument",
                ],
            },
            "analysis_question": _STRING,
            "expected_analysis": _STRING,
        },
    ),
}


SKILL_KEYS: tuple[str, ...] = (
    "evidence",
    "perspectives",
    "causes",
    "inquiry",
    "errors",
    "transfer",
    "explaining",
    "calibration",
)


def passage_paragraphs(text: str) -> list[str]:
    parts = [part.strip() for part in str(text or "").split("\n\n") if part.strip()]
    if parts:
        return parts
    stripped = str(text or "").strip()

