"""Voice and child-profile lines the goals tutor prompt still uses."""

from __future__ import annotations

from app.engine.choices import (
    METAPHORS,
    PERSONAS,
    SIDEKICKS,
    VOCABULARY_REGISTERS,
    VOICES,
)
from app.models import DEFAULT_TUTOR_DESCRIPTION, INTEREST_TAG_LABELS, Student, TutorProfile, effective_child_profile
from app.tutor_profile import effective_voice_settings

TEMPERATURE = 0.4
AFFECTS = ("engaged", "stuck", "guessing", "frustrated", "bored", "curious_stretch")

def _label(options: tuple[tuple[str, str], ...], value: str) -> str:
    for key, text in options:
        if key == value:
            return text
    return value


def _early_reading(level: str) -> bool:
    text = (level or "").strip().lower()
    return bool(text) and ("early" in text or text in {"beginning", "beginner", "pre-reader"})


def _a(label: str) -> str:
    text = (label or "").strip()
    if not text:
        return "the stored voice"
    lowered = text[0].lower() + text[1:]
    if lowered.startswith(("a ", "an ", "the ")):
        return lowered
    article = "an" if lowered[:1] in "aeiou" else "a"
    return f"{article} {lowered}"


def _lower_first(text: str) -> str:
    cleaned = (text or "").strip()
    if not cleaned:
        return ""
    return cleaned[0].lower() + cleaned[1:]


_PERSONA_DESCRIPTIONS = {
    "socratic_mentor": "a calm, respectful academic mentor (thoughtful Socratic guide without theatrical roleplay)",
    "coach": "a warm coach",
    "detective": "a curious detective",
    "explorer": "a field explorer",
    "storyteller": "a narrative storyteller",
    "sibling": "an encouraging older sibling",
    "wizard": "a playful wizard",
}

_VOCABULARY_REGISTER_RULES = {
    "adaptive_to_child": (
        "vocabulary_register is adaptive_to_child: match disciplinary terminology to the child's reading level and grade band."
    ),
    "everyday_conversational": (
        "vocabulary_register is everyday_conversational: use plain everyday words first and introduce technical terms only after the concept clicks."
    ),
    "academic_precision": (
        "vocabulary_register is academic_precision: use exact disciplinary vocabulary early, always paired with a brief kid-friendly gloss."
    ),
    "story_rich_expressive": (
        "vocabulary_register is story_rich_expressive: use vivid, expressive phrasing while still respecting the child's sentence-length cap."
    ),
}

_INTEREST_WEAVING_RULES = {
    "subtle_natural": (
        "interest_weaving is subtle_natural: one personal interest in the hook or one example when it fits. Do not force a hobby into every turn."
    ),
    "frequent_thematic": (
        "interest_weaving is frequent_thematic: frame examples, scenarios, and word problems around the child's personal interests whenever possible."
    ),
    "off": (
        "interest_weaving is off: do not pull from the child's personal interests; use neutral curriculum examples or the fallback metaphors domain."
    ),
}

_SIDEKICK_RULES = {
    "barnaby": "Barnaby the Badger may voice at most one short line on hooks or hints and never asks a second competing question.",
    "pixel": "Pixel the Robot may voice at most one short line on hooks or hints and never asks a second competing question.",
    "spark": "Spark the Dragon may voice at most one short line on hooks or hints and never asks a second competing question.",
}


def _voice_paragraph(profile: TutorProfile) -> str:
    voice = effective_voice_settings(profile)
    persona_key = str(voice.get("persona") or profile.persona or "coach")
    persona = _PERSONA_DESCRIPTIONS.get(persona_key) or _a(_label(PERSONAS, persona_key))
    raw_lex = str(getattr(profile, "vocabulary_register", None) or voice.get("vocabulary_register") or "")
    lexicon = _lower_first(_label(VOICES, raw_lex)) or _lower_first(_label(VOCABULARY_REGISTERS, str(voice.get("vocabulary_register") or ""))) or "plain"
    meta_key = str(voice.get("metaphors") or profile.metaphors or "everyday")
    if meta_key == "none":
        images = "plain language and no borrowed image"
    else:
        metaphor = _lower_first(_label(METAPHORS, meta_key))
        images = f"{metaphor} images" if metaphor else "plain language"
    side_key = str(voice.get("sidekick") or profile.sidekick or "none")
    if side_key in {"", "off", "none"}:
        company = ""
    else:
        company = f", and with {_a(_label(SIDEKICKS, side_key))}"
    return (
        f"Write as {persona}, in {lexicon} words, with {images}{company}. "
        "That voice does not change the block, the expected answer, or the score."
    )


def _how_to_sound(
    *,
    profile: TutorProfile,
    student: Student | None = None,
    turn_kind: str = "ask",
) -> list[str]:
    """Assemble Layer 3 ('How to sound') with the 6 orthogonal settings and cross-layer precedence contract."""
    voice = effective_voice_settings(profile)
    cp = effective_child_profile(student) if student is not None else {}
    persona_key = str(voice.get("persona") or "coach")
    vocab_reg = str(voice.get("vocabulary_register") or "adaptive_to_child")
    weaving = str(voice.get("interest_weaving") or "subtle_natural")
    meta_key = str(voice.get("metaphors") or "everyday")
    humor_key = str(voice.get("humor_and_wit") or "light_warm")
    sidekick_key = str(voice.get("sidekick") or "none")

    persona_label = _PERSONA_DESCRIPTIONS.get(persona_key) or _lower_first(_label(PERSONAS, persona_key))
    meta_label = _lower_first(_label(METAPHORS, meta_key)) or meta_key
    tone = str(cp.get("communication_tone") or "warm_and_encouraging")
    support = str(cp.get("learning_support") or "none")
    anxiety_or_gentle = support == "math_or_test_anxiety" or tone == "calm_and_gentle"
    # A miss rewrites humor in This turn, so this section stays byte-identical across turns.
    del turn_kind

    lines: list[str] = [_voice_paragraph(profile)]
    tutor_name = str(getattr(profile, "name", "") or "").strip()
    tutor_desc = str(getattr(profile, "description", "") or "").strip()
    if (tutor_name and tutor_name not in {"Default", "prompt-tester"}) or (
        tutor_desc and tutor_desc != DEFAULT_TUTOR_DESCRIPTION
    ):
        label = tutor_name or "Default"
        if tutor_desc:
            lines.append(f"Active tutor profile ({label}): {tutor_desc}")
        else:
            lines.append(f"Active tutor profile: {label}.")
    lines.append(
        f"Persona ({persona_label}) is the frame. communication_tone ({tone}) sets emotional intensity."
    )
    lines.append(
        "The child profile (reading_level, response_length, learning_support) exclusively owns sentence length, reading complexity, and paragraph length. "
        + _VOCABULARY_REGISTER_RULES.get(vocab_reg, _VOCABULARY_REGISTER_RULES["adaptive_to_child"])
    )
    lines.append(
        _INTEREST_WEAVING_RULES.get(weaving, _INTEREST_WEAVING_RULES["subtle_natural"])
        + f" Fallback analogy domain ({meta_label}): use it when interest_weaving is off, the child has no interests, or an interest does not fit."
    )

    if anxiety_or_gentle or humor_key == "none_straightforward":
        reason = (
            "math_or_test_anxiety or calm_and_gentle tone"
            if anxiety_or_gentle
            else "humor_and_wit is none_straightforward"
        )
        lines.append(
            f"Humor guardrail ({humor_key}): suppress jokes and banter on this turn ({reason}); stay clear, earnest, and supportive."
        )
    elif humor_key == "playful_banter":
        lines.append(
            "Humor & wit (playful_banter): witty energy on hooks and passes. No jokes on a nudge, scaffold, or reveal."
        )
    else:
        lines.append(
            "Humor & wit (light_warm): occasional warm wit on hooks and passes. No jokes on a nudge, scaffold, or reveal."
        )

    adult = bool(cp.get("grade_band") == "adult" or (student is not None and student.age is not None and student.age >= 18))
    if adult:
        lines.append(
            "Adult learner register (18+): keep the tone collegial and respectful, use adult real-world analogies, and skip kid sidekick framing."
        )
    if sidekick_key in _SIDEKICK_RULES and not adult:
        lines.append(f"Sidekick ({sidekick_key}): {_SIDEKICK_RULES[sidekick_key]}")
    elif sidekick_key not in {"", "none", "off"} and not adult:
        sidekick_label = _lower_first(_label(SIDEKICKS, sidekick_key)) or sidekick_key
        lines.append(
            f"Sidekick ({sidekick_label}): at most one short line on a hook or hint, and never a second question."
        )
    else:
        lines.append("Sidekick (none): do not include a sidekick character.")

    return lines


_GRADE_BAND_LABELS = {
    "early_elementary": "Early elementary (Grades K-2)",
    "upper_elementary": "Upper elementary (Grades 3-5)",
    "middle_school": "Middle school (Grades 6-8)",
    "high_school": "High school (Grades 9-12)",
    "adult": "Adult (18+)",
}

_READING_LEVEL_LINES = {
    "emerging": "Reading level emerging: very short sentences, sight words, and define new terms immediately.",
    "early_fluent": "Reading level early fluent: concrete sentences, one clause at a time.",
    "on_grade": "Reading level on grade: natural grade-level words and flow.",
    "advanced": "Reading level advanced: precise terms and richer sentences.",
}

_RESPONSE_LENGTH_LINES = {
    "bite_sized": "Keep response length bite-sized: 1 to 2 short sentences.",
    "balanced": "Keep response length balanced: 2 to 4 sentences.",
    "detailed": "Keep response length detailed: fuller explanations when a connection needs them.",
}

_EXPRESSION_STYLE_LINES = {
    "one_word_or_taps": "Expression style one-word replies or taps: on 1 to 3 words, validate the idea and model a full sentence.",
    "short_phrases": "Expression style short phrases: brief phrases or one sentence, and crisp follow-ups.",
    "conversational": "Expression style conversational: invite thinking out loud.",
    "analytical": "Expression style analytical: welcome fuller reasoning and precise pushback.",
}

_EXPLANATION_STYLE_LINES = {
    "concrete_examples": "Explanations use concrete examples from familiar objects and situations.",
    "step_by_step": "Explanations go step by step, one piece at a time.",
    "visual_spatial": "Explanations use visual-spatial framing: pictures, layouts, and described diagrams.",
    "story_and_analogy": "Explanations use a short story or an imagine-if comparison.",
    "pattern_and_rule": "Explanations state the rule first, then apply it.",
}

_CHALLENGE_APPETITE_LINES = {
    "needs_reassurance": "Challenge appetite needs reassurance: normalize mistakes and keep stakes low.",
    "steady": "Challenge appetite steady: normal scaffolding and pace.",
    "loves_a_challenge": "Challenge appetite loves a challenge: brisk pace, stretch prompts, few hints before they try.",
}

_COMMUNICATION_TONE_LINES = {
    "calm_and_gentle": "Tone calm and gentle: patient, low stimulation, no pressure.",
    "warm_and_encouraging": "Tone warm and encouraging: friendly and upbeat.",
    "playful_and_curious": "Tone playful and curious: light humor and wonder.",
    "direct_and_matter_of_fact": "Tone direct and matter-of-fact: the concept, without fluff.",
}

_LEARNING_SUPPORT_LINES = {
    "adhd_focus_friendly": "Learning support (ADHD focus-friendly): keep turns extra-crisp with an immediate hook and never stack multi-part instructions.",
    "dyslexia_reading_friendly": "Learning support (dyslexia reading-friendly): use simple phonics-friendly words, short lines, and avoid dense paragraphs.",
    "ell_language_support": "Learning support (ELL language support): avoid idioms, explain figurative phrases, and pair new terms with simple synonyms.",
    "math_or_test_anxiety": "Learning support (math or test anxiety): frame checks as low-stakes puzzles and never mention tests or grades.",
}


def _who_you_are_talking_to(
    student: Student,
    profile: TutorProfile,
    block: dict,
    interests: str,
    cfg: dict | None = None,
    active_block_state: dict | None = None,
    passage_reprint: bool = False,
    last_answer: str = "",
    frozen_tutor_note: str = "",
) -> list[str]:
    del cfg, active_block_state, last_answer
    cp = effective_child_profile(student)
    parts = [f"Speak to {student.display_name}."]
    age = student.age
    raw_level = (student.reading_level or "").strip()
    read_lvl = cp["reading_level"]
    early = _early_reading(raw_level) or read_lvl == "emerging"
    young = age is not None and age <= 8
    adult = cp["grade_band"] == "adult" or (age is not None and age >= 18)
    grade_label = _GRADE_BAND_LABELS.get(cp["grade_band"], cp["grade_band"])
    if adult:
        age_note = f"Age {age} ({grade_label})" if age is not None else grade_label
        parts.append(
            f"{age_note}: peer-level adult mentoring. Use mature, real-world examples and respectful direct framing; never talk down or use kid-only framing."
        )
    elif young and early:
        parts.append(
            f"Age {age} ({grade_label}) and an early reading level both mean shorter sentences and simpler examples."
        )
    elif young:
        parts.append(f"Age {age} ({grade_label}): shorter sentences and simpler examples.")
    elif age is not None:
        parts.append(f"Examples for a {age}-year-old in {grade_label}.")
    else:
        parts.append(f"No age is set ({grade_label}).")

    if early and not young:
        parts.append(
            "The reading level is early, so use shorter sentences, everyday sight words, and define any new term right away."
        )
    elif raw_level and raw_level not in _READING_LEVEL_LINES and not (early and young):
        parts.append(
            f"The reading level is {raw_level}. {_READING_LEVEL_LINES.get(read_lvl, _READING_LEVEL_LINES['on_grade'])}"
        )
    elif not raw_level and not (student.child_profile or {}).get("reading_level"):
        parts.append("No reading level is set.")
    elif not (early and young):
        parts.append(_READING_LEVEL_LINES.get(read_lvl, _READING_LEVEL_LINES["on_grade"]))

    if passage_reprint:
        parts.append("For the coaching only: " + _RESPONSE_LENGTH_LINES[cp["response_length"]])
        parts.append(
            "The response_length sentence cap applies ONLY to your coaching and question below the passage, "
            "never to the passage text itself."
        )
    else:
        parts.append(_RESPONSE_LENGTH_LINES.get(cp["response_length"], _RESPONSE_LENGTH_LINES["balanced"]))
    parts.append(_EXPRESSION_STYLE_LINES.get(cp["expression_style"], _EXPRESSION_STYLE_LINES["short_phrases"]))

    raw_modality = (student.modality or "").strip()
    expl_style = cp["explanation_style"]
    btype = str(block.get("type") or "").strip()
    if raw_modality.lower() == "visual" or expl_style == "visual_spatial":
        if btype in {"case_study", "worked_example", "spot_the_flaw"}:
            parts.append(
                "You may ask for a described picture on this block because it already has cases or steps. "
                + _EXPLANATION_STYLE_LINES["visual_spatial"]
            )
        else:
            parts.append("Stay in words on this block. " + _EXPLANATION_STYLE_LINES["visual_spatial"])
    elif raw_modality and raw_modality not in _EXPLANATION_STYLE_LINES:
        parts.append(
            f"Examples come through {raw_modality}. Stay in words. "
            + _EXPLANATION_STYLE_LINES.get(expl_style, _EXPLANATION_STYLE_LINES["concrete_examples"])
        )
    elif not raw_modality and not (student.child_profile or {}).get("explanation_style"):
        parts.append("No modality is set. Stay in words.")
    else:
        parts.append(_EXPLANATION_STYLE_LINES.get(expl_style, _EXPLANATION_STYLE_LINES["concrete_examples"]))

    parts.append(_CHALLENGE_APPETITE_LINES.get(cp["challenge_appetite"], _CHALLENGE_APPETITE_LINES["steady"]))
    parts.append(_COMMUNICATION_TONE_LINES.get(cp["communication_tone"], _COMMUNICATION_TONE_LINES["warm_and_encouraging"]))

    support = cp["learning_support"]
    if support in _LEARNING_SUPPORT_LINES:
        parts.append(_LEARNING_SUPPORT_LINES[support])

    tag_labels = [INTEREST_TAG_LABELS.get(tag, tag) for tag in cp["interest_tags"]]
    specific = cp["interests"] or (interests if interests and interests != "none named" else "")
    interest_pieces: list[str] = []
    for piece in [*tag_labels, *([specific] if specific else [])]:
        if piece and piece not in interest_pieces:
            interest_pieces.append(piece)
    named = ", ".join(interest_pieces)
    voice = effective_voice_settings(profile)
    weaving = str(voice.get("interest_weaving") or getattr(profile, "interest_weaving", None) or "subtle_natural")
    if weaving != "off" and named:
        parts.append(f"When an example would help, use one of these interests: {named}.")
    elif named:
        parts.append(f"The child cares about {named}. Keep examples inside the subject.")
    else:
        parts.append("Keep examples inside the subject.")
    note_lines = [line.strip() for line in str(frozen_tutor_note or "").splitlines() if line.strip()]
    if note_lines:
        return [" ".join(parts), *note_lines]
    return [" ".join(parts)]


def _explanation_depth_line(depth: int) -> str:
    lines = {
        1: "Explanation depth 1 of 5 (Concise Overview): use 2 to 3 clear sentences that hit the core idea. Strictly obey response_length.",
        2: "Explanation depth 2 of 5 (Focused Explanation): use one short paragraph of 3 to 4 sentences with one quick example. Respect response_length.",
        3: "Explanation depth 3 of 5 (Balanced Explanation + Example): give a clear explanation plus a concrete example in 4 to 6 sentences. You may exceed bite_sized by 1 or 2 sentences when clarity needs it.",
        4: "Explanation depth 4 of 5 (Detailed Multi-Angle Walkthrough): explain the topic in 1 to 2 well-structured paragraphs (5 to 8 sentences) with an example and why-it-works intuition.",
        5: "Explanation depth 5 of 5 (Comprehensive Deep Dive): give a rich multi-paragraph breakdown with intuition, the step-by-step mechanism, and a real-world example or analogy. Never cut a complex topic short.",
    }
    return lines.get(depth, lines[4])

