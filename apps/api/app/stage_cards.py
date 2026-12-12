"""Deterministic <100ms Stage Studio Block Cards & Static Openings (DFA-07 & DFA-08).

Whitelists ONLY learner-safe stimulus fields (`DFA-GATE-SPOILER`) across all 11
block schemas and generates instant, zero-LLM opening lines for static blocks.
"""

from __future__ import annotations


def _clean(val: object) -> str:
    return str(val or "").strip()


def rung_for_block(block_type: str, substep: str = "") -> tuple[int, str, bool]:
    """Map `(block_type, substep)` onto `(rung 1..4, badge_label, hard_exercise_badge)`."""
    btype = _clean(block_type)
    sub = _clean(substep)
    if btype in {"curiosity", "explanation"}:
        return 1, "Rung 1 · Explore & Notice", False
    if btype == "mcq" or (btype == "case_study" and sub == "predict") or (btype == "passage_ela" and sub == "central_idea"):
        return 2, "Rung 2 · Quick Check", False
    if btype in {"teach_back", "socratic"} or (btype == "case_study" and sub == "transfer") or (btype == "passage_ela" and sub == "craft_or_inference"):
        return 4, "🧠 Deep Thinking · Own Words", True
    return 3, "Rung 3 · Guided Practice", False


def build_active_block_card(
    block: dict | None,
    substep: str = "",
    state: dict | None = None,
    cfg: dict | None = None,
) -> dict | None:
    """Build a strictly spoiler-free `active_block_card` payload for Stage Studio (`DFA-GATE-SPOILER`)."""
    del cfg
    if not isinstance(block, dict):
        return None
    btype = _clean(block.get("type")) or "topic_goal"
    data = block.get("data") if isinstance(block.get("data"), dict) else {}
    st = state if isinstance(state, dict) else {}
    sub = _clean(substep) or _clean(st.get("substep"))
    rung, rung_label, hard_badge = rung_for_block(btype, sub)

    card: dict = {
        "block_id": _clean(block.get("id")),
        "block_type": btype,
        "substep": sub,
        "rung": rung,
        "rung_label": rung_label,
        "hard_exercise_badge": hard_badge,
    }

    if btype == "curiosity":
        branches = [
            _clean(item)
            for item in (data.get("wonder_branches") or [])
            if _clean(item)
        ]
        card.update(
            {
                "phenomenon_hook": _clean(data.get("phenomenon_hook")),
                "prediction_question": _clean(data.get("prediction_question")),
                "wonder_branches": branches,
            }
        )
    elif btype == "explanation":
        topics_out: list[dict] = []
        for raw_t in data.get("topics") or []:
            if isinstance(raw_t, dict):
                topics_out.append(
                    {
                        "title": _clean(raw_t.get("title")),
                        "explanation": _clean(raw_t.get("explanation")),
                        "analogy": _clean(raw_t.get("examples_or_analogies")),
                    }
                )
        card.update(
            {
                "block_title": _clean(data.get("block_title")),
                "topics": topics_out,
                "topic_index": int(st.get("topic_index") or 0),
                "summary_takeaway": _clean(data.get("summary_takeaway")) if sub == "summary_check" else "",
            }
        )
    elif btype == "mcq":
        mode = _clean(data.get("mode") or "static")
        safe_choices = [
            {"id": _clean(c.get("id")) or f"opt_{i + 1}", "text": _clean(c.get("text"))}
            for i, c in enumerate(data.get("choices") or [])
            if isinstance(c, dict) and _clean(c.get("text"))
        ]
        card.update(
            {
                "mode": mode,
                "question_stem": _clean(data.get("question_stem")),
                "choices": safe_choices,
            }
        )
    elif btype == "case_study":
        card.update(
            {
                "case_a": _clean(data.get("case_a")),
                "case_b": _clean(data.get("case_b")),
                "prediction_prompt": _clean(data.get("prediction_prompt")),
                "transfer_prompt": _clean(data.get("transfer_prompt")) if sub == "transfer" else "",
            }
        )
    elif btype == "worked_example":
        raw_steps = data.get("steps") if isinstance(data.get("steps"), list) else []
        try:
            faded_idx = int(data.get("faded_step_index", -1))
        except (TypeError, ValueError):
            faded_idx = -1
        safe_steps: list[dict] = []
        for idx, item in enumerate(raw_steps):
            if idx == faded_idx:
                safe_steps.append({"step_number": idx + 1, "text": "", "is_faded": True})
            else:
                txt = _clean(item.get("step_text")) if isinstance(item, dict) else _clean(item)
                safe_steps.append({"step_number": idx + 1, "text": txt, "is_faded": False})
        card.update(
            {
                "problem_statement": _clean(data.get("problem_statement")),
                "steps": safe_steps,
                "faded_step_index": faded_idx,
                "solo_problem": _clean(data.get("solo_problem")) if sub == "solo_solve" else "",
            }
        )
    elif btype == "spot_the_flaw":
        rookie = _clean(data.get("rookie_work"))
        lines = [ln.strip() for ln in rookie.splitlines() if ln.strip()]
        card.update(
            {
                "rookie_work": rookie,
                "rookie_lines": lines,
            }
        )
    elif btype == "retrieval_check":
        card.update(
            {
                "recall_prompt": _clean(data.get("recall_prompt")),
                "elaborative_why_prompt": _clean(data.get("elaborative_why_prompt")) if sub == "elaborate_why" else "",
            }
        )
    elif btype == "topic_goal":
        card.update(
            {
                "topic": _clean(data.get("topic")),
                "goal": _clean(data.get("goal")),
            }
        )
    elif btype == "passage_ela":
        card.update(
            {
                "passage_title": _clean(data.get("passage_title")),
                "passage_genre": _clean(data.get("passage_genre")),
                "passage_text": _clean(data.get("passage_text")),
                "central_idea_question": _clean(data.get("central_idea_question")),
                "evidence_prompt": _clean(data.get("evidence_prompt")),
                "analysis_question": _clean(data.get("analysis_question")) if sub == "craft_or_inference" else "",
            }
        )
    elif btype == "socratic":
        card.update(
            {
                "central_dilemma": _clean(data.get("central_dilemma")),
                "initial_probe": _clean(data.get("initial_probe")),
            }
        )
    elif btype == "teach_back":
        concepts = [_clean(c) for c in (data.get("required_concepts") or []) if _clean(c)]
        is_followup = sub.startswith("peer_follow_up")
        card.update(
            {
                "peer_persona_prompt": _clean(data.get("peer_persona_prompt")),
                "required_concepts": concepts,
                "peer_follow_up_question": _clean(data.get("peer_follow_up_question")) if is_followup else "",
            }
        )

    return card


def deterministic_block_opening_speech(
    block: dict | None,
    substep: str = "",
    cfg: dict | None = None,
) -> str | None:
    """Return a zero-LLM deterministic opening tutor message for static blocks (`<100ms`), or `None` for `mcq:dynamic`."""
    del cfg
    if not isinstance(block, dict):
        return None
    btype = _clean(block.get("type")) or "topic_goal"
    data = block.get("data") if isinstance(block.get("data"), dict) else {}

    if btype == "mcq":
        if _clean(data.get("mode") or "static") == "dynamic":
            return None
        stem = _clean(data.get("question_stem"))
        return stem or "Choose the best answer below."

    if btype == "curiosity":
        hook = _clean(data.get("phenomenon_hook"))
        question = _clean(data.get("prediction_question")) or "What do you predict is happening here?"
        return f"{hook}\n\n{question}".strip() if hook else question

    if btype == "explanation":
        topics = data.get("topics") if isinstance(data.get("topics"), list) else []
        first = topics[0] if topics and isinstance(topics[0], dict) else {}
        title = _clean(first.get("title")) or _clean(data.get("block_title"))
        exp = _clean(first.get("explanation"))
        analogy = _clean(first.get("examples_or_analogies"))
        parts = [p for p in [f"{title}: {exp}" if title and exp else (exp or title), analogy] if p]
        body = " ".join(parts) or "Let's explore this core idea."
        return f"{body}\n\nDoes this click so far, or want another angle?"

    if btype == "worked_example":
        prob = _clean(data.get("problem_statement"))
        raw_steps = data.get("steps") if isinstance(data.get("steps"), list) else []
        try:
            faded_idx = int(data.get("faded_step_index", 0))
        except (TypeError, ValueError):
            faded_idx = 0
        lines: list[str] = []
        for idx, item in enumerate(raw_steps):
            if idx == faded_idx:
                lines.append(f"Step {idx + 1}: [Your turn — what goes here?]")
            else:
                txt = _clean(item.get("step_text")) if isinstance(item, dict) else _clean(item)
                if txt:
                    lines.append(f"Step {idx + 1}: {txt}")
        steps_str = "\n".join(lines)
        return f"Let's work through {prob}:\n{steps_str}".strip() if prob else (steps_str or "Complete the missing step.")

    if btype == "case_study":
        ca = _clean(data.get("case_a"))
        cb = _clean(data.get("case_b"))
        pred = _clean(data.get("prediction_prompt")) or "Compare Case A and Case B — what do you predict?"
        cases = f"Compare these two cases:\n• Case A: {ca}\n• Case B: {cb}"
        if substep == "contrast_and_rule":
            return f"Case A: {ca}\nCase B: {cb}\n\nWhat general rule explains the difference?"
        if substep in {"", "predict"}:
            from app.kc_prompt import case_predict_mounts_card

            # The card asks a one-case question. A prompt that needs both cases is asked here.
            if case_predict_mounts_card(block):
                return cases.strip()
            return f"{cases}\n\n{_clean(data.get('prediction_prompt')) or pred}".strip()
        return f"{cases}\n\n{pred}".strip()

    if btype == "spot_the_flaw":
        rookie = _clean(data.get("rookie_work"))
        return f"Take a look at this attempt:\n{rookie}\n\nWhere does the reasoning go off track, and how would you fix it?".strip()

    if btype == "retrieval_check":
        prompt = _clean(data.get("recall_prompt"))
        return prompt or "Quick memory check: what is the key idea you remember?"

    if btype == "passage_ela":
        question = _clean(data.get("central_idea_question")) or "Read the passage card above — what is its central idea?"
        return question

    if btype == "socratic":
        dilemma = _clean(data.get("central_dilemma"))
        probe = _clean(data.get("initial_probe")) or "Where do you stand, and why?"
        return f"{dilemma}\n\n{probe}".strip() if dilemma else probe

    if btype == "teach_back":
        persona = _clean(data.get("peer_persona_prompt"))
        return persona or "Teach this idea in your own words as if explaining it to a curious friend."

    # topic_goal fallback
    topic = _clean(data.get("topic"))
    goal = _clean(data.get("goal"))
    if substep == "explain" and topic:
        return f"Let's explore {topic}. Ready to jump in, or have a quick question first?"
    return goal or topic or "What is your take on this idea?"
