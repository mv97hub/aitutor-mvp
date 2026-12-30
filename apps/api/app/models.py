from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

AGE_BANDS = ("6-8", "9-11", "12-14", "15-17", "18+")

GRADE_BANDS = (
    "early_elementary",
    "upper_elementary",
    "middle_school",
    "high_school",
    "adult",
)
READING_LEVELS = (
    "emerging",
    "early_fluent",
    "on_grade",
    "advanced",
)
RESPONSE_LENGTHS = (
    "bite_sized",
    "balanced",
    "detailed",
)
EXPRESSION_STYLES = (
    "one_word_or_taps",
    "short_phrases",
    "conversational",
    "analytical",
)
EXPLANATION_STYLES = (
    "concrete_examples",
    "step_by_step",
    "visual_spatial",
    "story_and_analogy",
    "pattern_and_rule",
)
CHALLENGE_APPETITES = (
    "needs_reassurance",
    "steady",
    "loves_a_challenge",
)
COMMUNICATION_TONES = (
    "calm_and_gentle",
    "warm_and_encouraging",
    "playful_and_curious",
    "direct_and_matter_of_fact",
)
LEARNING_SUPPORTS = (
    "none",
    "adhd_focus_friendly",
    "dyslexia_reading_friendly",
    "ell_language_support",
    "math_or_test_anxiety",
)
SPEECH_MODES = (
    "two_way",
    "listen_only",
    "off",
)
DEFAULT_SPEECH_MODE = "two_way"
INTEREST_TAGS = (
    "sports_and_games",
    "video_games",
    "animals_and_nature",
    "space_and_science",
    "art_and_design",
    "music_and_dance",
    "building_and_coding",
    "cooking_and_food",
    "cars_and_trains",
    "stories_and_comics",
)

INTEREST_TAG_LABELS: dict[str, str] = {
    "sports_and_games": "Sports & games",
    "video_games": "Video games",
    "animals_and_nature": "Animals & nature",
    "space_and_science": "Space & science",
    "art_and_design": "Art & design",
    "music_and_dance": "Music & dance",
    "building_and_coding": "Building & coding",
    "cooking_and_food": "Cooking & food",
    "cars_and_trains": "Cars & trains",
    "stories_and_comics": "Stories & comics",
}


def grade_band_for_age(age: int | None) -> str:
    if age is None:
        return "upper_elementary"
    if age <= 7:
        return "early_elementary"
    if age <= 10:
        return "upper_elementary"
    if age <= 13:
        return "middle_school"
    if age < 18:
        return "high_school"
    return "adult"


def normalize_reading_level(raw: str | None) -> str:
    val = (raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    if val in READING_LEVELS:
        return val
    if val in {"early_reader", "early", "beginner", "k_2", "emerging_reader"}:
        return "emerging"
    if val in {"middle_grade", "early_fluent_reader", "elementary"}:
        return "early_fluent"
    if val in {"grade_level", "on_grade_level", "standard"}:
        return "on_grade"
    if val in {"high_school", "above_grade", "advanced_reader", "college"}:
        return "advanced"
    if any(token in val for token in ("early", "emerg", "begin", "simple", "short")):
        return "emerging"
    if any(token in val for token in ("high", "advanc", "above")):
        return "advanced"
    return "on_grade"


def normalize_explanation_style(raw: str | None) -> str:
    val = (raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    if val in EXPLANATION_STYLES:
        return val
    if val in {"visual", "picture", "diagram", "spatial"} or "visual" in val:
        return "visual_spatial"
    if val in {"story", "narrative", "analogy", "metaphor"} or "story" in val:
        return "story_and_analogy"
    if val in {"steps", "procedural", "sequential"} or "step" in val:
        return "step_by_step"
    if val in {"verbal", "rule", "pattern", "abstract", "logic"} or "rule" in val:
        return "pattern_and_rule"
    return "concrete_examples"


def normalize_interest_tags(raw: object) -> list[str]:
    if isinstance(raw, str):
        items = [part.strip() for part in raw.split(",") if part.strip()]
    elif isinstance(raw, (list, tuple)):
        items = [str(part).strip() for part in raw if str(part).strip()]
    else:
        items = []
    out: list[str] = []
    for item in items:
        key = item.lower().replace("-", "_").replace(" ", "_")
        if key in INTEREST_TAGS and key not in out:
            out.append(key)
        if len(out) >= 4:
            break
    return out


DEEPSEEK_FLASH_MODEL = "~deepseek/deepseek-flash-latest"
LEGACY_DEEPSEEK_FLASH_MODEL = "deepseek/deepseek-flash-latest"
TUTOR_MODELS = (
    "gpt-4o-mini",
    "gpt-4o",
    "gpt-4.1-mini",
    "gpt-4.1",
    "gpt-6.1-sol",
    "gpt-6-luna",
    DEEPSEEK_FLASH_MODEL,
)
DEFAULT_TUTOR_MODEL = "gpt-6-luna"


def normalize_tutor_model(raw: object) -> str:
    """The child tutor model. Unknown ids fall back to gpt-6-luna. The legacy DeepSeek id maps to the tilde alias."""
    chosen = str(raw or "").strip()
    if chosen == LEGACY_DEEPSEEK_FLASH_MODEL:
        chosen = DEEPSEEK_FLASH_MODEL
    return chosen if chosen in TUTOR_MODELS else DEFAULT_TUTOR_MODEL


def normalize_speech_mode(raw: object) -> str:
    val = str(raw or "").strip().lower()
    return val if val in SPEECH_MODES else DEFAULT_SPEECH_MODE


def default_child_profile(age: int | None = 10) -> dict:
    adult = age is not None and age >= 18
    return {
        "tutor_model": DEFAULT_TUTOR_MODEL,
        "grade_band": grade_band_for_age(age),
        "reading_level": "advanced" if adult else "on_grade",
        "response_length": "balanced",
        "expression_style": "conversational" if adult else "short_phrases",
        "explanation_style": "concrete_examples",
        "challenge_appetite": "steady",
        "communication_tone": "warm_and_encouraging",
        "learning_support": "none",
        "speech_mode": DEFAULT_SPEECH_MODE,
        "interest_tags": [],
        "interests": "",
        "avatar_preset": "",
        "avatar_url": "",
    }


def child_avatar_preset(raw: object) -> str:
    """A blank preset means the child card shows initials. Unknown ids are dropped."""
    val = str(raw or "").strip()
    if not val:
        return ""
    from app.tutor_profile import AVATAR_PRESET_SET

    return val if val in AVATAR_PRESET_SET else ""


def normalize_child_profile(
    raw: dict | None,
    *,
    age: int | None = None,
    reading_level: str | None = None,
    modality: str | None = None,
    interests: list[str] | str | None = None,
    tutor_model: str | None = None,
) -> dict:
    src = raw if isinstance(raw, dict) else {}
    base = default_child_profile(age)
    base["tutor_model"] = normalize_tutor_model(src.get("tutor_model") or tutor_model)

    gb = str(src.get("grade_band") or "").strip()
    base["grade_band"] = gb if gb in GRADE_BANDS else grade_band_for_age(age)

    rl_raw = src.get("reading_level") or reading_level
    base["reading_level"] = normalize_reading_level(str(rl_raw) if rl_raw else None)

    resp_len = str(src.get("response_length") or "").strip()
    if resp_len in RESPONSE_LENGTHS:
        base["response_length"] = resp_len

    expr = str(src.get("expression_style") or "").strip()
    if expr in EXPRESSION_STYLES:
        base["expression_style"] = expr

    expl_raw = src.get("explanation_style") or modality
    base["explanation_style"] = normalize_explanation_style(str(expl_raw) if expl_raw else None)

    chal = str(src.get("challenge_appetite") or "").strip()
    if chal in CHALLENGE_APPETITES:
        base["challenge_appetite"] = chal

    tone = str(src.get("communication_tone") or "").strip()
    if tone in COMMUNICATION_TONES:
        base["communication_tone"] = tone

    supp = str(src.get("learning_support") or src.get("learning_accommodation") or "").strip()
    if supp in LEARNING_SUPPORTS:
        base["learning_support"] = supp

    base["speech_mode"] = normalize_speech_mode(src.get("speech_mode"))

    base["interest_tags"] = normalize_interest_tags(src.get("interest_tags"))

    fav_raw = src.get("interests")
    if fav_raw is None and interests is not None:
        if isinstance(interests, str):
            fav_raw = interests
        elif isinstance(interests, (list, tuple)):
            fav_raw = ", ".join(str(x).strip() for x in interests if str(x).strip())
    base["interests"] = str(fav_raw or "").strip()[:120]
    base["avatar_preset"] = child_avatar_preset(src.get("avatar_preset"))
    base["avatar_url"] = str(src.get("avatar_url") or "").strip()[:200_000]
    return base


def effective_child_profile(student: "Student | None") -> dict:
    if student is None:
        return default_child_profile(None)
    raw = getattr(student, "child_profile", None)
    return normalize_child_profile(
        raw if isinstance(raw, dict) else {},
        age=student.age,
        reading_level=student.reading_level,
        modality=student.modality,
        interests=student.interests,
    )


class Student(Base):
    """Layer 2 lives here. Older tutor_* columns are not what kid chat reads.

    Kid chat reads the single tutor_profiles row. These columns stay so a
    saved student row is not rewritten by a migration.
    """

    __tablename__ = "students"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    age: Mapped[int | None] = mapped_column(Integer)
    reading_level: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    modality: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    interests: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    child_profile: Mapped[dict] = mapped_column(JSON, nullable=False, default=default_child_profile)
    tutor_persona: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    tutor_lexicon: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tutor_metaphors: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tutor_sidekick: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    tutor_socratic_strictness: Mapped[str] = mapped_column(
        String(40), nullable=False, default="balanced"
    )
    tutor_struggle_window: Mapped[str] = mapped_column(
        String(40), nullable=False, default="minimum"
    )
    tutor_anti_spoiler: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tutor_pacing: Mapped[str] = mapped_column(
        String(80), nullable=False, default="short-turns-one-question"
    )
    preferred_tutor_profile_id: Mapped[str | None] = mapped_column(
        String(120),
        ForeignKey("tutor_profiles.id", ondelete="SET NULL"),
        nullable=True,
        default=None,
    )
    is_test: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    sessions: Mapped[list[Session]] = relationship(back_populates="student")


ALL_BLOCK_TYPES = (
    "topic_goal",
    "mcq",
    "case_study",
    "socratic",
    "curiosity",
    "worked_example",
    "spot_the_flaw",
    "teach_back",
    "retrieval_check",
    "explanation",
    "passage_ela",
)


def default_allowed_block_types() -> list[str]:
    return list(ALL_BLOCK_TYPES)


def default_kc_tutor_config() -> dict:
    return {
        "overarching": {
            "orient_framing": "elaborate_outline",
            "instructional_stance": "guided_discovery",
            "scaffolding_escalation": "progressive_nudge_then_scaffold",
            "stay_on_course": "brief_answer_then_return",
            "misconception_policy": "explain_and_retry_once",
            "prerequisite_support_policy": "inline_micro_recap",
            "encouragement_style": "process_praise",
            "close_summary_depth": "diagnostic_strengths_and_gaps",
        },
        "voice": {
            "persona": "coach",
            "vocabulary_register": "adaptive_to_child",
            "interest_weaving": "subtle_natural",
            "metaphors": "everyday",
            "humor_and_wit": "light_warm",
            "sidekick": "none",
        },
        "blocks": {
            "topic_goal": {
                "explanation_depth": 3,
                "max_retries_before_reveal": 3,
                "hint_ladder_style": "progressive_nudge_analogy_scaffold",
                "goal_evaluation_strictness": "conceptual_gist",
                "fragment_self_explanation": True,
                "enrichment_mode": "on_request",
            },
            "mcq": {
                "max_retry_attempts": 2,
                "wrong_answer_explanation_depth": 2,
                "disable_eliminated_choices": True,
                "confirm_why_on_correct": "on_retry_only",
                "correct_pass_explanation_depth": "reinforce_why",
            },
            "case_study": {
                "case_presentation": "sequential_predict_then_contrast",
                "explanation_depth": 3,
                "max_retries_before_reveal": 3,
                "require_transfer_application": True,
            },
            "socratic": {
                "dialogue_depth_turns": 2,
                "challenge_intensity": "counterexample_entrapment",
                "max_retries_before_reveal": 3,
                "hint_when_stuck": "highlight_contradiction",
            },
            "curiosity": {
                "max_wonder_turns": 2,
                "require_initial_prediction": True,
                "counts_toward_mastery_score": False,
                "hook_framing_style": "mystery_paradox",
            },
            "worked_example": {
                "fading_level": "single_blanked_step",
                "require_step_self_explanation": True,
                "max_retries_before_reveal": 2,
                "wrong_step_explanation_depth": 2,
            },
            "spot_the_flaw": {
                "critique_depth": "identify_and_correct",
                "wrong_answer_explanation_depth": 2,
                "max_retries_before_reveal": 2,
                "show_misconception_why": True,
            },
            "teach_back": {
                "peer_confusion_level": "curious_beginner",
                "follow_up_questions_count": 1,
                "max_retries_before_reveal": 2,
                "evaluation_strictness": "plain_language_clarity",
            },
            "retrieval_check": {
                "cue_scaffolding": "cued_hint_on_first_miss",
                "require_elaborative_why": True,
                "max_retries_before_reveal": 2,
                "accept_paraphrase": True,
            },
            "explanation": {
                "explanation_depth": 4,
                "allow_depth_override_student_length": True,
                "elaboration_style_on_question": "fresh_analogy_and_example",
                "check_in_prompt_style": "questions_or_elaborate",
                "end_of_block_summary_style": "bulleted_recap_with_takeaway",
                "counts_toward_mastery_score": False,
            },
            "passage_ela": {
                "passage_ela_display_mode": "full_on_open",
                "passage_ela_evidence_mode": "quote_or_close_paraphrase",
                "passage_ela_scaffold_style": "point_to_paragraph",
                "passage_ela_max_attempts_per_step": 2,
                "passage_ela_reread_policy": "free_reprint",
            },
        },
    }


DEFAULT_TUTOR_DESCRIPTION = (
    "Standard balanced AI Tutor profile using research-backed guided discovery "
    "and adaptive child vocabulary."
)


class TutorProfile(Base):
    """A configurable AI Tutor profile (Default + custom profiles)."""

    __tablename__ = "tutor_profiles"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_tutor_profiles_slug"),
        CheckConstraint(
            "instructive >= 1 AND instructive <= 5",
            name="ck_tutor_profiles_instructive",
        ),
    )

    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    name: Mapped[str] = mapped_column(
        String(120), nullable=False, default="Default", server_default="Default"
    )
    slug: Mapped[str] = mapped_column(
        String(120), nullable=False, default="default", server_default="default"
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default=DEFAULT_TUTOR_DESCRIPTION,
        server_default=DEFAULT_TUTOR_DESCRIPTION,
    )
    avatar_preset: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="default_circle",
        server_default="default_circle",
    )
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    is_test: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    instructive: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    persona: Mapped[str] = mapped_column(String(40), nullable=False)
    lexicon: Mapped[str] = mapped_column(String(40), nullable=False)
    voice_override: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metaphors: Mapped[str] = mapped_column(String(40), nullable=False)
    sidekick: Mapped[str] = mapped_column(String(40), nullable=False)
    struggle_window: Mapped[str] = mapped_column(String(16), nullable=False, default="standard")
    anti_spoiler: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    one_question: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    use_interests: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    stay_on_course: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    growth_praise: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    misconception_policy: Mapped[str] = mapped_column(
        String(32), nullable=False, default="retry_once", server_default="retry_once"
    )
    self_explanation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    enrichment: Mapped[str] = mapped_column(
        String(16), nullable=False, default="on_request", server_default="on_request"
    )
    kc_tutor_config: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=default_kc_tutor_config, server_default="{}"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Course(Base):
    """A published course. Columns match the studio draft that import copies."""

    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint(
            "audience IN ('6-8', '9-11', '12-14', '15-17', '18+')",
            name="ck_courses_audience",
        ),
        CheckConstraint(
            "quiz_minutes IN (2, 5, 10)",
            name="ck_courses_quiz_minutes",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    audience: Mapped[str] = mapped_column(String(8), nullable=False, default="9-11")
    quest_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    goals_per_quest: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    quiz_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    in_catalog: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    quests: Mapped[list[Quest]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="Quest.position",
    )


class Quest(Base):
    __tablename__ = "quests"
    __table_args__ = (
        UniqueConstraint("course_id", "position", name="uq_quests_course_position"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    course: Mapped[Course] = relationship(back_populates="quests")
    goals: Mapped[list[QuestGoal]] = relationship(
        back_populates="quest",
        cascade="all, delete-orphan",
        order_by="QuestGoal.position",
    )
    close: Mapped[QuestClose | None] = relationship(
        back_populates="quest",
        cascade="all, delete-orphan",
        uselist=False,
    )
    sessions: Mapped[list[Session]] = relationship(back_populates="quest")


class QuestGoal(Base):
    """One learning goal and the single criterion that finishes it."""

    __tablename__ = "quest_goals"
    __table_args__ = (
        UniqueConstraint("quest_id", "position", name="uq_quest_goals_position"),
        CheckConstraint("position >= 1", name="ck_quest_goals_position"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    quest_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    learning_goal: Mapped[str] = mapped_column(Text, nullable=False, default="")
    success_criterion: Mapped[str] = mapped_column(Text, nullable=False, default="")

    quest: Mapped[Quest] = relationship(back_populates="goals")


class QuestClose(Base):
    """How a quest ends. Same columns as the studio close."""

    __tablename__ = "quest_closes"
    __table_args__ = (
        CheckConstraint(
            "close_style IN ('one', 'several')",
            name="ck_quest_closes_style",
        ),
        CheckConstraint(
            "answer_style IN ('multiple_choice', 'essay', 'mixed')",
            name="ck_quest_closes_answer",
        ),
        CheckConstraint(
            "choice_mode IS NULL OR choice_mode IN ('predefined', 'dynamic')",
            name="ck_quest_closes_choice",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    quest_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quests.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    close_style: Mapped[str] = mapped_column(String(16), nullable=False)
    answer_style: Mapped[str] = mapped_column(String(32), nullable=False)
    choice_mode: Mapped[str | None] = mapped_column(String(16))
    items: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    intent: Mapped[str] = mapped_column(Text, nullable=False, default="")

    quest: Mapped[Quest] = relationship(back_populates="close")


class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress', 'completed')", name="ck_sessions_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quest_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quests.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    current_goal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("quest_goals.id", ondelete="SET NULL")
    )
    close_started: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    close_question_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_progress")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    student: Mapped[Student] = relationship(back_populates="sessions")
    quest: Mapped[Quest] = relationship(back_populates="sessions")
    current_goal: Mapped[QuestGoal | None] = relationship()
    messages: Mapped[list[Message]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="Message.seq",
    )
    results: Mapped[list[GoalResult]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="GoalResult.seq",
    )
    prompts: Mapped[list[ModelPrompt]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ModelPrompt.seq",
    )


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("session_id", "seq", name="uq_messages_session_seq"),
        CheckConstraint("role IN ('user', 'assistant')", name="ck_messages_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    client_id: Mapped[str | None] = mapped_column(String(200), unique=True)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[Session] = relationship(back_populates="messages")


class GoalResult(Base):
    """A goal's criterion, or the close answer, for one turn."""

    __tablename__ = "goal_results"
    __table_args__ = (
        UniqueConstraint("session_id", "seq", name="uq_goal_results_session_seq"),
        CheckConstraint("score >= 0 AND score <= 100", name="ck_goal_results_score"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    goal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("quest_goals.id", ondelete="SET NULL")
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    feedback: Mapped[str] = mapped_column(Text, nullable=False)
    criterion: Mapped[str] = mapped_column(Text, nullable=False, default="")
    answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    misconception: Mapped[str | None] = mapped_column(Text)
    hint_tier: Mapped[str | None] = mapped_column(String(16))
    choice: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[Session] = relationship(back_populates="results")
    goal: Mapped[QuestGoal | None] = relationship()


class ModelPrompt(Base):
    """One model call: the system prompt plus the messages sent to the model."""

    __tablename__ = "model_prompts"
    __table_args__ = (
        UniqueConstraint("session_id", "seq", name="uq_model_prompts_session_seq"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("messages.id", ondelete="SET NULL"), index=True
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    messages: Mapped[list] = mapped_column(JSON, nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[Session] = relationship(back_populates="prompts")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class StudioCourse(Base):
    """A course built in CreateCourse. Separate from the tutor courses table."""

    __tablename__ = "studio_courses"
    __table_args__ = (
        CheckConstraint(
            "depth IN ('survey', 'standard', 'go_deep')",
            name="ck_studio_courses_depth",
        ),
        CheckConstraint(
            "quiz_minutes IN (2, 5, 10)",
            name="ck_studio_courses_quiz_minutes",
        ),
        CheckConstraint("schema_version >= 1", name="ck_studio_courses_schema_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    audience: Mapped[str] = mapped_column(Text, nullable=False, default="")
    quest_count: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    goals_per_quest: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    focus: Mapped[str] = mapped_column(Text, nullable=False, default="")
    theme: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    depth: Mapped[str] = mapped_column(String(16), nullable=False, default="standard")
    quiz_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=5, server_default="5")
    sources: Mapped[str] = mapped_column(Text, nullable=False, default="")
    preferences: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ready: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )

    quests: Mapped[list["StudioQuest"]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="StudioQuest.position",
    )
    messages: Mapped[list["StudioMessage"]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="StudioMessage.seq",
    )


class StudioQuest(Base):
    """A quest on the course. Every goal, including the first, is its own row."""

    __tablename__ = "studio_quests"
    __table_args__ = (
        UniqueConstraint("course_id", "code", name="uq_studio_quests_course_code"),
        CheckConstraint("position >= 1", name="ck_studio_quests_position"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("studio_courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)

    course: Mapped[StudioCourse] = relationship(back_populates="quests")
    close: Mapped["StudioQuestClose | None"] = relationship(
        back_populates="quest",
        cascade="all, delete-orphan",
        uselist=False,
    )
    goals: Mapped[list["StudioQuestGoal"]] = relationship(
        back_populates="quest",
        cascade="all, delete-orphan",
        order_by="StudioQuestGoal.position",
    )


class StudioQuestGoal(Base):
    """One goal on a quest, including the first."""

    __tablename__ = "studio_quest_goals"
    __table_args__ = (
        UniqueConstraint("quest_id", "position", name="uq_studio_quest_goals_position"),
        CheckConstraint("position >= 1", name="ck_studio_quest_goals_position"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    quest_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("studio_quests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    learning_goal: Mapped[str] = mapped_column(Text, nullable=False, default="")
    success_criterion: Mapped[str] = mapped_column(Text, nullable=False, default="")

    quest: Mapped[StudioQuest] = relationship(back_populates="goals")


class StudioQuestClose(Base):
    """How a quest ends. One row per quest. Dynamic choices store intent only."""

    __tablename__ = "studio_quest_close"
    __table_args__ = (
        CheckConstraint(
            "close_style IN ('one', 'several')",
            name="ck_studio_quest_close_style",
        ),
        CheckConstraint(
            "answer_style IN ('multiple_choice', 'essay', 'mixed')",
            name="ck_studio_quest_close_answer",
        ),
        CheckConstraint(
            "choice_mode IS NULL OR choice_mode IN ('predefined', 'dynamic')",
            name="ck_studio_quest_close_choice",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    quest_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("studio_quests.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    close_style: Mapped[str] = mapped_column(String(16), nullable=False)
    answer_style: Mapped[str] = mapped_column(String(32), nullable=False)
    choice_mode: Mapped[str | None] = mapped_column(String(16))
    items: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    intent: Mapped[str] = mapped_column(Text, nullable=False, default="")

    quest: Mapped[StudioQuest] = relationship(back_populates="close")


class StudioMessage(Base):
    """Creation chat for one studio course. Not a kid session."""

    __tablename__ = "studio_messages"
    __table_args__ = (
        UniqueConstraint("course_id", "seq", name="uq_studio_messages_course_seq"),
        CheckConstraint("role IN ('user', 'assistant')", name="ck_studio_messages_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("studio_courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    proposal: Mapped[dict | None] = mapped_column(JSON)
    applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )

    course: Mapped[StudioCourse] = relationship(back_populates="messages")


class StudioSettings(Base):
    """The CreateCourse model. The kid tutor does not read this row."""

    __tablename__ = "studio_settings"
    __table_args__ = (
        CheckConstraint("id = 'default'", name="ck_studio_settings_singleton"),
        CheckConstraint(
            "model IN ('gpt-4o-mini', 'gpt-4o', 'gpt-4.1-mini', 'gpt-6-luna', "
            "'deepseek/deepseek-flash-latest', '~deepseek/deepseek-flash-latest')",
            name="ck_studio_settings_model",
        ),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    model: Mapped[str] = mapped_column(String(64), nullable=False, default="gpt-6-luna")


def without_legacy_blocks(value: object) -> list:
    """Drop the retired type blob so it cannot appear as a block."""
    if not isinstance(value, list):
        return []
    return [
        item
        for item in value
        if not (isinstance(item, dict) and str(item.get("type") or "") == "_legacy")
    ]


class BlockList(TypeDecorator):
    """JSON block list. A retired `_legacy` blob is removed on read and on write."""

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return []
        return without_legacy_blocks(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return []
        return without_legacy_blocks(value)


class KcNode(Base):
    """One knowledge component. The kid chat and the course catalog do not read this table."""

    __tablename__ = "kc_nodes"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    outline: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    topics: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    blocks: Mapped[list] = mapped_column(BlockList, nullable=False, default=list, server_default="[]")
    mastery_spec: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    learning_spec: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    core_truth: Mapped[str] = mapped_column(Text, nullable=False, default="")
    rubric: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    misconceptions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    standards: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    prerequisite_codes: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    encompasses_codes: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    marked_complete: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    history: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )

    def __init__(self, **kwargs):
        # In-memory only. These are not columns and are not written into blocks.
        self._kc_type_memory = kwargs.pop("kc_type", None)
        fields = kwargs.pop("type_fields", None)
        self._type_fields_memory = fields if isinstance(fields, dict) else {}
        super().__init__(**kwargs)

    @property
    def kc_type(self) -> str | None:
        value = getattr(self, "_kc_type_memory", None)
        text = str(value).strip() if value else ""
        return text or None

    @property
    def type_fields(self) -> dict:
        raw = getattr(self, "_type_fields_memory", None)
        return raw if isinstance(raw, dict) else {}


class KcEdge(Base):
    """A prerequisite or an encompasses link. Both ends are knowledge components."""

    __tablename__ = "kc_edges"
    __table_args__ = (
        UniqueConstraint("from_kc", "to_kc", "kind", name="uq_kc_edges_ends_kind"),
        CheckConstraint(
            "kind IN ('prerequisite_of', 'encompasses')",
            name="ck_kc_edges_kind",
        ),
        CheckConstraint("from_kc <> to_kc", name="ck_kc_edges_distinct"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    from_kc: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    to_kc: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1)


class KcGoal(Base):
    """A Plane 2 course: a goal made of knowledge components. Not a quest course."""

    __tablename__ = "kc_goals"
    __table_args__ = (
        CheckConstraint(
            "audience IN ('6-8', '9-11', '12-14', '15-17', '18+')",
            name="ck_kc_goals_audience",
        ),
        CheckConstraint(
            "kind IN ('mastery', 'time_boxed', 'curiosity')",
            name="ck_kc_goals_kind",
        ),
        CheckConstraint(
            "minutes IS NULL OR minutes > 0",
            name="ck_kc_goals_minutes",
        ),
        CheckConstraint(
            "catalog_tier IN ('core', 'enrichment', 'custom')",
            name="ck_kc_goals_catalog_tier",
        ),
        CheckConstraint(
            "upvotes_count >= 0",
            name="ck_kc_goals_upvotes_non_negative",
        ),
        CheckConstraint(
            "lesson_format IN ('blocks', 'items')",
            name="ck_kc_goals_lesson_format",
        ),
        CheckConstraint(
            "steering_mode IN ('free_chat_scored', 'tutor_proposes')",
            name="ck_kc_goals_steering_mode",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    audience: Mapped[str] = mapped_column(String(8), nullable=False, default="9-11")
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="mastery")
    minutes: Mapped[int | None] = mapped_column(Integer)
    target_kc_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    allowed_block_types: Mapped[list] = mapped_column(
        JSON, nullable=False, default=default_allowed_block_types, server_default="[]"
    )
    intake: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    brief: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    blueprint: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    drafting: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    standards: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    ready: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    history: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    catalog_tier: Mapped[str] = mapped_column(String(24), nullable=False, default="core", server_default="core")
    upvotes_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    default_archetype: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # The parent who started the course from the parent portal. There is no login,
    # so this is a label and a filter for the Courses tab, not a lock.
    created_by_parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("parents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # When the course was first marked ready. An edit that takes it off the child
    # list keeps this date.
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lesson_format: Mapped[str] = mapped_column(String(16), nullable=False, default="items", server_default="items")
    steering_mode: Mapped[str] = mapped_column(
        String(24), nullable=False, default="tutor_proposes", server_default="tutor_proposes"
    )
    outcomes: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    done_rule: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    maps: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    map_outlines: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    pending_map_outline: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class KcState(Base):
    """What one student knows about one component."""

    __tablename__ = "kc_states"
    __table_args__ = (
        UniqueConstraint("student_id", "kc_id", name="uq_kc_states_student_kc"),
        CheckConstraint(
            "status IN ('unknown', 'fragile', 'known')",
            name="ck_kc_states_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    kc_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    stability: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    last_practiced: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result: Mapped[dict | None] = mapped_column(JSON)


class KcSession(Base):
    """One session is one component. Tutor settings are not copied onto this row.

    session_overlay holds only the levers moved in this chat. The shared tutor
    profile is not written, and an empty object means the chat still reads My
    Settings and that profile.
    """

    __tablename__ = "kc_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress', 'completed')",
            name="ck_kc_sessions_status",
        ),
        CheckConstraint(
            "scoring_version IN (1, 2)",
            name="ck_kc_sessions_scoring_version",
        ),
        CheckConstraint(
            "verdict IS NULL OR verdict IN ('known', 'fragile', 'unassessed')",
            name="ck_kc_sessions_verdict",
        ),
        CheckConstraint(
            "graph2_judge_status IN ('none', 'pending', 'completed', 'failed', 'skipped')",
            name="ck_kc_sessions_graph2_judge_status",
        ),
        CheckConstraint(
            "affect IN ('', 'engaged', 'stuck', 'guessing', 'frustrated', 'bored', 'curious_stretch')",
            name="ck_kc_sessions_affect",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kc_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tutor_profile_id: Mapped[str | None] = mapped_column(
        String(120),
        ForeignKey("tutor_profiles.id", ondelete="SET NULL"),
        nullable=True,
        default=None,
    )
    recipe: Mapped[str] = mapped_column(String(40), nullable=False, default="block_walk", server_default="block_walk")
    step: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_block_id: Mapped[str | None] = mapped_column(String(80))
    active_block_state: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    block_results: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    score: Mapped[int | None] = mapped_column(Integer)
    scoring_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    course_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_course_runs.id", ondelete="SET NULL"), nullable=True
    )
    verdict: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="in_progress")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    redirect_kc_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="SET NULL")
    )
    hint_tier: Mapped[str] = mapped_column(String(16), nullable=False, default="nudge", server_default="nudge")
    move_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    reveals: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    off_course_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    affect: Mapped[str] = mapped_column(String(16), nullable=False, default="", server_default="")
    enrichment_turns: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    help_requested: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    rubric_met: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    last_misconception: Mapped[str] = mapped_column(String(240), nullable=False, default="", server_default="")
    frozen_tutor_note: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    close_end_card: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    session_overlay: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict, server_default=text("'{}'")
    )
    steering_mode: Mapped[str | None] = mapped_column(String(24), nullable=True)
    item_state: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    learner_model: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    graph2_judge_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="none", server_default="none"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )

    student: Mapped[Student] = relationship()
    goal: Mapped[KcGoal] = relationship()
    component: Mapped[KcNode] = relationship(foreign_keys=[kc_id])
    messages: Mapped[list["KcMessage"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="KcMessage.seq",
    )
    prompts: Mapped[list["KcModelPrompt"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="KcModelPrompt.seq",
    )


class KcCourseRun(Base):
    """One start of a course for one child. A restart stores a new row."""

    __tablename__ = "kc_course_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    # Set once, when every target lesson on this start is settled. A restart
    # does not clear it. The new start stays empty until that start finishes.
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class KcCourseRating(Base):
    """One parent's stars and comment on one course.

    One row per parent per course. Saving again replaces the stars and the
    comment. There is no reply thread.
    """

    __tablename__ = "kc_course_ratings"
    __table_args__ = (
        UniqueConstraint("parent_id", "goal_id", name="uq_kc_course_ratings_parent_goal"),
        CheckConstraint("stars >= 1 AND stars <= 5", name="ck_kc_course_ratings_stars"),
        CheckConstraint("char_length(comment) <= 280", name="ck_kc_course_ratings_comment"),
        Index("ix_kc_course_ratings_goal_id", "goal_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    goal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False
    )
    parent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("parents.id", ondelete="CASCADE"), nullable=False
    )
    stars: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, server_default=func.now(), nullable=False
    )


class KcVisit(Base):
    """One block visit inside a session."""

    __tablename__ = "kc_visits"
    __table_args__ = (
        CheckConstraint("status IN ('open', 'finished')", name="ck_kc_visits_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_course_runs.id", ondelete="SET NULL"), nullable=True
    )
    block_id: Mapped[str] = mapped_column(String(80), nullable=False)
    block_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open", server_default="open")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class KcRequirement(Base):
    """One requirement observation inside a visit."""

    __tablename__ = "kc_requirements"
    __table_args__ = (
        CheckConstraint("role IN ('assessed', 'participation')", name="ck_kc_requirements_role"),
        CheckConstraint(
            "observation IN ('open', 'insufficient', 'assisted', 'independent', 'participated')",
            name="ck_kc_requirements_observation",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    visit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_visits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requirement_key: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False, default="", server_default="")
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    observation: Mapped[str] = mapped_column(String(16), nullable=False, default="open", server_default="open")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    gave_up: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")


class KcTurnReceipt(Base):
    """One claim for one client turn. A committed row is the saved response."""

    __tablename__ = "kc_turn_receipts"
    __table_args__ = (
        UniqueConstraint("session_id", "client_turn_id", name="uq_kc_turn_receipts_session_turn"),
        CheckConstraint("route IN ('answer', 'speech')", name="ck_kc_turn_receipts_route"),
        CheckConstraint("status IN ('claimed', 'committed')", name="ck_kc_turn_receipts_status"),
        Index(
            "uq_kc_turn_receipts_speech_opening",
            "session_id",
            "revision",
            unique=True,
            postgresql_where=text("route = 'speech'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_turn_id: Mapped[str] = mapped_column(String(80), nullable=False)
    route: Mapped[str] = mapped_column(String(16), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="", server_default="")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="claimed", server_default="claimed")
    result: Mapped[dict | None] = mapped_column(JSON)
    opening_key: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class KcMessage(Base):
    """A turn inside one component session. Not a kid-chat message."""

    __tablename__ = "kc_messages"
    __table_args__ = (
        UniqueConstraint("session_id", "seq", name="uq_kc_messages_session_seq"),
        CheckConstraint("role IN ('user', 'assistant')", name="ck_kc_messages_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    step: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    diagram: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )

    session: Mapped[KcSession] = relationship(back_populates="messages")


class KcEvidence(Base):
    """One recorded moment where the child showed a learning goal."""

    __tablename__ = "kc_evidence"
    __table_args__ = (
        UniqueConstraint("session_id", "item_id", "kind", "message_seq", name="uq_kc_evidence_once"),
        CheckConstraint("kind IN ('check', 'own_words')", name="ck_kc_evidence_kind"),
        CheckConstraint(
            "status IN ('pending', 'counted', 'rejected', 'void')",
            name="ck_kc_evidence_status",
        ),
        CheckConstraint(
            "decided_by IN ('code', 'scorer', 'tutor')",
            name="ck_kc_evidence_decided_by",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kc_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False
    )
    item_id: Mapped[str] = mapped_column(String(32), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    with_help: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    decided_by: Mapped[str] = mapped_column(String(16), nullable=False)
    message_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    check_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    quote: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    reason: Mapped[str] = mapped_column(String(48), nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class KcTesterNote(Base):
    """Product feedback written during a lesson. Not a grade, and not a chat line.

    The note points at the session and the last stored message. It does not
    copy the transcript, and the tutor does not read it on the next turn.
    """

    __tablename__ = "kc_tester_notes"
    __table_args__ = (
        CheckConstraint(
            "char_length(note) >= 1 AND char_length(note) <= 2000",
            name="ck_kc_tester_notes_note",
        ),
        CheckConstraint(
            "char_length(suggestion) <= 2000",
            name="ck_kc_tester_notes_suggestion",
        ),
        Index("ix_kc_tester_notes_session_id", "session_id"),
        Index("ix_kc_tester_notes_student_id", "student_id"),
        Index("ix_kc_tester_notes_goal_id", "goal_id"),
        Index("ix_kc_tester_notes_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False
    )
    anchor_message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_messages.id", ondelete="SET NULL"), nullable=True
    )
    anchor_seq: Mapped[int | None] = mapped_column(Integer, nullable=True)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    goal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False
    )
    kc_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False
    )
    step_label: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    active_block_type: Mapped[str] = mapped_column(String(80), nullable=False, default="", server_default="")
    active_substep_label: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    reply_in_flight: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    note: Mapped[str] = mapped_column(Text, nullable=False)
    suggestion: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    tutor_profile_id: Mapped[str | None] = mapped_column(
        String(120),
        ForeignKey("tutor_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    tutor_model: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")


class KcModelPrompt(Base):
    """One model call for a component session: the system prompt and the messages sent."""

    __tablename__ = "kc_model_prompts"
    __table_args__ = (
        UniqueConstraint("session_id", "seq", name="uq_kc_model_prompts_session_seq"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_messages.id", ondelete="SET NULL"), index=True
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    messages: Mapped[list] = mapped_column(JSON, nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    rubric_met: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    misconception: Mapped[str | None] = mapped_column(Text)
    decision: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[KcSession] = relationship(back_populates="prompts")


class TutorTokenUsage(Base):
    """One provider usage row per tutor model call. Counts are not re-tokenized here."""

    __tablename__ = "tutor_token_usage"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('speak', 'answer', 'judge', 'score', 'tts', 'asr')",
            name="ck_tutor_token_usage_kind",
        ),
        CheckConstraint(
            "(kind IN ('speak', 'answer', 'judge', 'score') AND session_id IS NOT NULL) OR kind IN ('tts', 'asr')",
            name="ck_tutor_token_usage_session_for_chat",
        ),
        Index("ix_tutor_token_usage_student_created", "student_id", "created_at"),
        Index("ix_tutor_token_usage_created_at", "created_at"),
        Index("ix_tutor_token_usage_session_id", "session_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=True
    )
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="SET NULL"), nullable=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_messages.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cached_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class TtsAudioCache(Base):
    """Tier-2 shared static curriculum TTS audio cache (zero child PII, bounded LRU)."""

    __tablename__ = "tts_audio_cache"
    __table_args__ = (
        CheckConstraint(
            "byte_length > 0 AND byte_length <= 524288",
            name="ck_tts_audio_cache_byte_length",
        ),
        Index("ix_tts_audio_cache_last_accessed", "last_accessed_at"),
    )

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    voice_preset: Mapped[str] = mapped_column(String(40), nullable=False)
    speed: Mapped[str] = mapped_column(String(8), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(32), nullable=False, default="audio/mpeg")
    byte_length: Mapped[int] = mapped_column(Integer, nullable=False)
    audio_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    hit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    last_accessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class KcCreatorMessage(Base):
    """One turn of the KC Creator chat for a component. Not a kid-tutor kc_messages row."""

    __tablename__ = "kc_creator_messages"
    __table_args__ = (
        UniqueConstraint("node_id", "seq", name="uq_kc_creator_messages_node_seq"),
        CheckConstraint("role IN ('user', 'assistant')", name="ck_kc_creator_messages_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    node_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    draft: Mapped[dict | None] = mapped_column(JSON)
    applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class AiSafetySettings(Base):
    """The one global safety row. It is not stored on a tutor profile."""

    __tablename__ = "ai_safety_settings"
    __table_args__ = (
        CheckConstraint("id = 'global'", name="ck_ai_safety_settings_singleton"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    settings: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class AiSafetyEvent(Base):
    """One flagged tutor turn, kept apart from the chat transcript."""

    __tablename__ = "ai_safety_events"
    __table_args__ = (
        CheckConstraint(
            "category IN ('distress', 'inappropriate_content', 'personal_info', 'manipulation', 'other')",
            name="ck_ai_safety_events_category",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kc_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    kc_message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_messages.id", ondelete="SET NULL"), nullable=True
    )
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=True
    )
    node_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=True
    )
    tutor_profile_id: Mapped[str | None] = mapped_column(
        String(120),
        ForeignKey("tutor_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    strictness: Mapped[str] = mapped_column(String(40), nullable=False)
    child_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tutor_reply: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)


class Parent(Base):
    """A grown-up who can see chats and progress for the children linked to them.

    There is no login. The id in the URL is the only gate, like the kid pages.
    """

    __tablename__ = "parents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    household_coop_quest: Mapped[dict | None] = mapped_column(JSON, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class ParentStudent(Base):
    """Many-to-many link: a child can have several parents and a parent several children."""

    __tablename__ = "parent_students"
    __table_args__ = (UniqueConstraint("parent_id", "student_id", name="uq_parent_students_pair"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    parent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("parents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class HarnessPersona(Base):
    """A reusable test child. A run stores its own copy of these fields."""

    __tablename__ = "harness_personas"
    __table_args__ = (
        UniqueConstraint("number", name="uq_harness_personas_number"),
        UniqueConstraint("name", name="uq_harness_personas_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    age: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    child_profile: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    traits: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class HarnessSuite(Base):
    __tablename__ = "harness_suites"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    plan: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    baseline_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("harness_runs.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class HarnessRun(Base):
    __tablename__ = "harness_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'paused', 'stalled', 'completed', 'cancelled')",
            name="ck_harness_runs_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    plan: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    totals: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    code_version: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    suite_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("harness_suites.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class HarnessChat(Base):
    __tablename__ = "harness_chats"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'paused', 'completed', 'cancelled', 'failed')",
            name="ck_harness_chats_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("harness_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    persona_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("harness_personas.id", ondelete="SET NULL"), nullable=True
    )
    child_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"), nullable=True
    )
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="SET NULL"), nullable=True
    )
    course_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    component_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    tutor_model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    child_model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    judge_model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    tutor_profile_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    settings_copy: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    seed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    iteration: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    behavior: Mapped[str] = mapped_column(String(16), nullable=False, default="rule")
    script: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    ended_how: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    tokens: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    cost_usd: Mapped[str | None] = mapped_column(String(32), nullable=True)
    luna_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    turn_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_nudges: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    stuck_answers: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    pending_turn: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    claim_generation: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class HarnessTurn(Base):
    __tablename__ = "harness_turns"
    __table_args__ = (UniqueConstraint("chat_id", "seq", name="uq_harness_turns_chat_seq"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    chat_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("harness_chats.id", ondelete="CASCADE"), nullable=False, index=True
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    intent: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    child_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    inner_state: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    session_before: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    session_after: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    child_tokens: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    child_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    elapsed_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class HarnessEvaluation(Base):
    __tablename__ = "harness_evaluations"
    __table_args__ = (
        CheckConstraint("kind IN ('automatic', 'judged', 'hand')", name="ck_harness_evaluations_kind"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    chat_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("harness_chats.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    checks: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    scores: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    rubric_version: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    judge_model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    child_realism: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class HarnessRecommendation(Base):
    __tablename__ = "harness_recommendations"
    __table_args__ = (
        CheckConstraint("kind IN ('setting', 'reword', 'remove', 'add')", name="ck_harness_recommendations_kind"),
        CheckConstraint(
            "status IN ('new', 'accepted', 'rejected', 'on_trial', 'shipped', 'verified', 'regressed')",
            name="ck_harness_recommendations_status",
        ),
        CheckConstraint(
            "prompt_direction IN ('shorter', 'longer', 'same')",
            name="ck_harness_recommendations_direction",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("harness_runs.id", ondelete="SET NULL"), nullable=True)
    suite_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("harness_suites.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    evidence: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    cause_class: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    place: Mapped[str] = mapped_column(Text, nullable=False, default="")
    proposed: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    prompt_direction: Mapped[str] = mapped_column(String(16), nullable=False, default="same")
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="reword")
    risk: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confidence: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="new")
    trial_profile_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class StudentEducationalState(Base):
    """Graph-2 longitudinal educational state for one real student.

    Harness / test children are never written here. The live tutor never reads
    the eight skill scores or the radar — only the frozen plain-text note
    copied onto KcSession when the next component opens.
    """

    __tablename__ = "student_educational_state"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    skills: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    hint_uptake: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    block_affinity: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    expression_stats: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    biomarkers: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    tutor_note: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    tutor_note_component_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="SET NULL"), nullable=True
    )
    tutor_note_course_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="SET NULL"), nullable=True
    )
    learner_memory: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class LearnerCourseState(Base):
    """Course-scoped learner memory, course mode, parent locks, and F5 placement state."""

    __tablename__ = "learner_course_state"
    __table_args__ = (
        UniqueConstraint("student_id", "goal_id", name="uq_learner_course_state_student_goal"),
        CheckConstraint(
            "course_mode IN ('explore', 'mastery', 'exam_prep')",
            name="ck_learner_course_state_course_mode",
        ),
        CheckConstraint(
            "placement_status IN ('not_started', 'in_progress', 'completed', 'skipped')",
            name="ck_learner_course_state_placement_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    misconceptions: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    unlock_notes: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    analogies_worked: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    course_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="mastery", server_default="mastery")
    parent_policy_locks: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    placement_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="not_started", server_default="not_started"
    )
    placement_state: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    course_summary: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class LearnerCuriosityNode(Base):
    """One side question saved in the Wonder Jar."""

    __tablename__ = "learner_curiosity_nodes"
    __table_args__ = (
        CheckConstraint("source IN ('child', 'tutor')", name="ck_learner_curiosity_nodes_source"),
        CheckConstraint(
            "status IN ('saved', 'explored', 'dismissed')",
            name="ck_learner_curiosity_nodes_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False)
    kc_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("kc_nodes.id", ondelete="SET NULL"), nullable=True)
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="SET NULL"), nullable=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="saved", server_default="saved")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    explored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SkillObservation(Base):
    """Append-only ledger of one graded Graph-2 skill observation from a closed component."""

    __tablename__ = "skill_observation"
    __table_args__ = (
        CheckConstraint(
            "skill IN ('evidence', 'perspectives', 'causes', 'inquiry', "
            "'errors', 'transfer', 'explaining', 'calibration')",
            name="ck_skill_observation_skill",
        ),
        CheckConstraint("rubric_grade >= 0 AND rubric_grade <= 3", name="ck_skill_observation_grade"),
        CheckConstraint(
            "cap_applied IS NULL OR cap_applied IN ('revealed', 'giveaway', 'overlap')",
            name="ck_skill_observation_cap",
        ),
        CheckConstraint("capped_y >= 0.0 AND capped_y <= 1.0", name="ck_skill_observation_capped_y"),
        UniqueConstraint("session_id", "skill", name="uq_skill_observation_session_skill"),
        Index("ix_skill_observation_student_skill", "student_id", "skill", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    goal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="SET NULL"), nullable=True
    )
    kc_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    block_id: Mapped[str] = mapped_column(String(80), nullable=False, default="", server_default="")
    block_type: Mapped[str] = mapped_column(String(40), nullable=False, default="", server_default="")
    claim_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    skill: Mapped[str] = mapped_column(String(32), nullable=False)
    rubric_grade: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_y: Mapped[float] = mapped_column(Float, nullable=False)
    cap_applied: Mapped[str | None] = mapped_column(String(24), nullable=True)
    capped_y: Mapped[float] = mapped_column(Float, nullable=False)
    score_before: Mapped[float] = mapped_column(Float, nullable=False)
    score_after: Mapped[float] = mapped_column(Float, nullable=False)
    obs_index: Mapped[int] = mapped_column(Integer, nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class BlindExam(Base):
    """Frozen isomorphic Pre-Test or Post-Test generated strictly from quarantined course metadata."""

    __tablename__ = "blind_exams"
    __table_args__ = (
        CheckConstraint("phase IN ('pre', 'post')", name="ck_blind_exams_phase"),
        CheckConstraint("version >= 1", name="ck_blind_exams_version"),
        UniqueConstraint("goal_id", "phase", "version", name="uq_blind_exams_goal_phase_version"),
        Index("ix_blind_exams_goal_phase", "goal_id", "phase", "spec_fingerprint"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    goal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False
    )
    phase: Mapped[str] = mapped_column(String(16), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    spec_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, default="", server_default="")
    items: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    rubric_key: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class BlindExamAttempt(Base):
    """Graded Pre/Post blind exam submission (human learner or harness epistemic sandbox)."""

    __tablename__ = "blind_exam_attempts"
    __table_args__ = (
        CheckConstraint("phase IN ('pre', 'post')", name="ck_blind_exam_attempts_phase"),
        CheckConstraint("mode IN ('human', 'epistemic_sandbox')", name="ck_blind_exam_attempts_mode"),
        CheckConstraint("status IN ('in_progress', 'graded')", name="ck_blind_exam_attempts_status"),
        CheckConstraint(
            "raw_score IS NULL OR (raw_score >= 0.0 AND raw_score <= 1.0)",
            name="ck_blind_exam_attempts_raw_score",
        ),
        Index(
            "ix_blind_exam_attempts_student_goal_phase",
            "student_id",
            "goal_id",
            "phase",
            "submitted_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    exam_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("blind_exams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=True
    )
    harness_chat_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    phase: Mapped[str] = mapped_column(String(16), nullable=False)
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="human", server_default="human")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="graded", server_default="graded")
    answers: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    item_grades: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    raw_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    mcq_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    transfer_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    paired_pre_attempt_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    paired_pre_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    hake_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ParentSessionDigest(Base):
    """Auto-persisted parent-safe session digest written at component close (F6).

    Harness / test children are never written here. Contains no raw chat text or prompts.
    """

    __tablename__ = "parent_session_digests"
    __table_args__ = (
        CheckConstraint(
            "trajectory_state IN ('flourishing', 'steady_progress', 'needs_reinforcement', 'struggling', 'returning')",
            name="ck_parent_session_digests_trajectory",
        ),
        UniqueConstraint("session_id", name="uq_parent_session_digests_session_id"),
        Index("ix_parent_session_digests_student_created", "student_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False
    )
    goal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="SET NULL"), nullable=True
    )
    kc_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False
    )
    trajectory_state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="steady_progress", server_default="steady_progress"
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    talking_points: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    biomarkers_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    recommended_interventions: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    milestone_badge: Mapped[dict | None] = mapped_column(JSON, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class TeacherShareToken(Base):
    """Revocable SHA-256 token granting read-only teacher snapshot access (F6).

    Raw token is shown once at creation; only its SHA-256 hex digest is persisted.
    """

    __tablename__ = "teacher_share_tokens"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_teacher_share_tokens_hash"),
        Index("ix_teacher_share_tokens_parent_student", "parent_id", "student_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(16), nullable=False, default="", server_default="")
    parent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("parents.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    goal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="SET NULL"), nullable=True
    )
    label: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class LearnerHabitState(Base):
    """Longitudinal CURR habit state, Freeze Shields, zero-shame 48h repair & Sparks (DFA-10)."""

    __tablename__ = "learner_habit_state"
    __table_args__ = (
        CheckConstraint(
            "markov_state IN ('new', 'current', 'at_risk_wau', 'reactivated', 'resurrected', 'dormant')",
            name="ck_learner_habit_state_markov",
        ),
        CheckConstraint(
            "freeze_shields >= 0 AND freeze_shields <= 2",
            name="ck_learner_habit_state_shields",
        ),
        CheckConstraint(
            "sparks_balance >= 0",
            name="ck_learner_habit_state_sparks",
        ),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC", server_default="UTC")
    markov_state: Mapped[str] = mapped_column(String(24), nullable=False, default="new", server_default="new")
    rhythm_streak_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    longest_streak_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    total_active_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    prior_streak_before_break: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_qualified_date: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    freeze_shields: Mapped[int] = mapped_column(Integer, nullable=False, default=2, server_default="2")
    repair_eligible_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    sparks_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    unlocked_cosmetics: Mapped[list] = mapped_column(JSON, nullable=False, default=list, server_default="[]")
    monthly_badges: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class LearnerDailyQuest(Base):
    """Daily Bronze / Silver / Gold mastery quests per learner local date (DFA-10)."""

    __tablename__ = "learner_daily_quests"
    __table_args__ = (
        UniqueConstraint("student_id", "local_date", name="uq_learner_daily_quests_student_date"),
        Index("ix_learner_daily_quests_student_date", "student_id", "local_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    local_date: Mapped[date] = mapped_column(Date, nullable=False)
    quests_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict, server_default="{}")
    daily_done_celebrated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    quest_points_earned: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )


class SleepConsolidationChest(Base):
    """Overnight memory consolidation chest maturing at 06:00 next morning (DFA-10)."""

    __tablename__ = "sleep_consolidation_chests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('maturing', 'ready', 'claimed', 'expired')",
            name="ck_sleep_consolidation_chests_status",
        ),
        Index("ix_sleep_consolidation_chests_student_status", "student_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False
    )
    kc_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="maturing", server_default="maturing")
    unlocks_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, server_default=func.now(), nullable=False
    )
