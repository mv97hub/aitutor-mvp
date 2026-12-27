"""Database side of the KC Course Creator pipeline.

app/kc_pipeline.py holds the prompts and checkers. This module reads and writes
the course row: the brief, the blueprint, and the draft state. The model call
itself runs in the web app, one stage at a time.
"""

from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.kc import (
    _blocks_for_new_component,
    _nodes_by_code,
    _now,
    _sync_edges,
    _other_codes,
    apply_component,
    clean_model_component,
    clear_course_components,
    course_of_node,
    load_targets,
    slug_code,
)
from app.mastery import parse_mastery_spec
from app.kc_model import checked_model
from app.kc_pipeline import (
    apply_review,
    apply_unit_mastery,
    assemble_blueprint,
    blueprint_bundle,
    brief_bundle,
    chat_bundle,
    clean_blueprint_edit,
    clean_brief,
    INTAKE_TEXT_FIELDS,
    clean_intake,
    clean_unit,
    component_range,
    components_of,
    interpret_chat,
    locked_paste_count,
    is_matched_curriculum,
    missing_intake,
    pipeline_state,
    review_bundle,
    unit_bundle,
)
from app.kc_standards import (
    clean_statements,
    paste_count,
    read_statements,
    standard_label,
    statements_from_intake,
    syllabus_requested,
    syllabus_statements,
)
from app.models import KcNode
from app.models import KcGoal

STAGES = ("brief", "blueprint", "unit", "review")


def _course(goal: KcGoal) -> dict:
    return {
        "title": goal.title,
        "description": goal.description or "",
        "audience": goal.audience,
        "kind": goal.kind,
        "minutes": goal.minutes,
        "intake": clean_intake(goal.intake),
        "statements": read_statements(goal.standards),
        "lesson_format": "items",
    }


def _drafting(goal: KcGoal) -> dict:
    return dict(goal.drafting) if isinstance(goal.drafting, dict) else {}


def _keep_parent_shell(goal: KcGoal, drafting: dict) -> dict:
    """A parent builder shell lives beside the pipeline draft. Replacing the draft must not drop it."""
    previous = goal.drafting if isinstance(goal.drafting, dict) else {}
    shell = previous.get("parent_shell")
    if isinstance(shell, dict):
        drafting["parent_shell"] = shell
    for key in ("goals_hand_edited", "goals_drafted"):
        if key not in drafting and isinstance(previous.get(key), list):
            drafting[key] = list(previous.get(key) or [])
    return drafting


def _blueprint(goal: KcGoal) -> dict:
    return goal.blueprint if isinstance(goal.blueprint, dict) else {}


def _fail(status: int, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail=message)


def _statement_course(intake: dict, statements: list) -> bool:
    pasted = bool(statements) or bool(syllabus_requested(intake) and (intake.get("standard_text") or intake.get("source_text")))
    return bool(intake.get("standard") or pasted)


def pipeline_out(goal: KcGoal) -> dict:
    intake = clean_intake(goal.intake)
    statements = read_statements(goal.standards)
    state = pipeline_state(
        brief=goal.brief or "",
        blueprint=_blueprint(goal),
        drafting=_drafting(goal),
        standards=statements,
        standard_chosen=_statement_course(intake, statements),
    )
    state["missing"] = missing_intake(
        title=goal.title,
        description=goal.description or "",
        audience=goal.audience,
        intake=intake,
    )
    return state


def _checked(stage: str) -> str:
    if stage not in STAGES:
        raise _fail(404, "That stage does not exist.")
    return stage


def _model(model: str) -> str:
    try:
        return checked_model(model)
    except ValueError as exc:
        raise _fail(422, str(exc)) from exc


def _landed_parts(drafting: dict, stage: str) -> list[dict]:
    key = {"blueprint": "blueprint_parts", "review": "review_parts"}.get(stage, "")
    if not key:
        return []
    landed: list[dict] = []
    for item in drafting.get(key) or []:
        if not isinstance(item, dict):
            break
        landed.append(item)
    return landed


def _with_landed(bundle: dict, drafting: dict, stage: str) -> dict:
    landed = _landed_parts(drafting, stage)
    if not landed:
        return bundle
    return {**bundle, "landed": landed}


def keep_stage_part(db: Session, goal: KcGoal, stage: str, index: int, result: object) -> dict:
    """Store one unit of a split blueprint or course check. Later units can still fail."""
    stage = _checked(stage)
    if stage not in ("blueprint", "review"):
        raise _fail(404, "That stage does not keep a unit.")
    if not isinstance(result, dict):
        raise _fail(422, "The model reply could not be read.")
    if index < 0 or index > 100:
        raise _fail(422, "That unit is out of range.")
    drafting = _drafting(goal)
    key = "blueprint_parts" if stage == "blueprint" else "review_parts"
    parts = [item if isinstance(item, dict) else None for item in (drafting.get(key) or [])]
    if index > len(parts):
        raise _fail(409, "An earlier unit is not stored yet.")
    if index == len(parts):
        parts.append(result)
    else:
        parts[index] = result
        parts = parts[: index + 1]
    drafting[key] = parts
    goal.drafting = _keep_parent_shell(goal, drafting)
    db.flush()
    return {"kept": len([item for item in parts if isinstance(item, dict)])}


def stage_prompt(db: Session, goal: KcGoal, stage: str, model: str, unit: int | None) -> dict:
    """The prompt bundle for one stage. Raises 409 when the stage is not next."""
    del db
    stage = _checked(stage)
    chosen = _model(model)
    course = _course(goal)
    drafting = _drafting(goal)
    blueprint = _blueprint(goal)
    brief = goal.brief or ""
    state = pipeline_out(goal)
    if stage == "brief":
        if state["missing"]:
            raise _fail(422, "Fill in " + ", ".join(state["missing"]) + " before drafting.")
        return brief_bundle(course=course, answers=list(drafting.get("answers") or []), model=chosen)
    if not brief or state["questions"]:
        raise _fail(409, "Write the brief and answer its follow-ups first.")
    if stage == "blueprint":
        if _statement_course(course["intake"], course["statements"]) and not drafting.get("standards_confirmed"):
            raise _fail(409, "Check the standard statements before the blueprint.")
        try:
            return _with_landed(blueprint_bundle(course=course, brief=brief, model=chosen), drafting, stage)
        except ValueError as exc:
            raise _fail(422, str(exc)) from exc
    units = blueprint.get("units") or []
    if not units or not drafting.get("approved"):
        raise _fail(409, "Approve the blueprint first.")
    descriptions = dict(drafting.get("units") or {})
    done = int(drafting.get("units_done") or 0)
    if stage == "unit":
        index = done if unit is None else unit
        if index != done or index >= len(units):
            raise _fail(409, f"Unit {done + 1} is the next unit to write.")
        return unit_bundle(
            course=course,
            brief=brief,
            blueprint=blueprint,
            descriptions=descriptions,
            unit_index=index,
            model=chosen,
        )
    if done < len(units):
        raise _fail(409, "Write every unit before the review.")
    return _with_landed(
        review_bundle(course=course, brief=brief, blueprint=blueprint, descriptions=descriptions, model=chosen),
        drafting,
        stage,
    )


def store_stage(db: Session, goal: KcGoal, stage: str, result: object, unit: int | None) -> dict:
    """Check one stage result and store it. Raises 422 with a message the model can act on."""
    stage = _checked(stage)
    drafting = _drafting(goal)
    blueprint = _blueprint(goal)
    taken = set(_nodes_by_code(db))
    try:
        if stage == "brief":
            answers = list(drafting.get("answers") or [])
            intake = clean_intake(goal.intake)
            brief, questions = clean_brief(result, answered=bool(answers))
            pasted = statements_from_intake(intake)
            recall = bool(intake["standard"]) and not pasted
            kept_paste = False
            if recall:
                raw_statements = result.get("statements") if isinstance(result, dict) else None
                if not raw_statements:
                    raise ValueError("Recall the statements for this standard and grade. Return at least one.")
                statements = clean_statements(raw_statements)
                source = "recalled"
            elif pasted:
                statements = pasted
                source = "pasted"
            else:
                stored_statements = read_statements(goal.standards)
                if stored_statements and paste_count(str(intake.get("source_text") or ""), syllabus=True) >= 2:
                    statements = stored_statements
                    source = "pasted"
                    kept_paste = True
                else:
                    statements = []
                    source = ""
            if intake["standard"]:
                label = standard_label(intake["standard"], intake.get("standard_name") or "")
                note = f"The standard is {label}, {intake['standard_grade']}."
                if note not in brief:
                    brief = f"{brief} {note}"
                if source == "recalled" and "should be checked" not in brief:
                    brief = f"{brief} The statement list is recalled and should be checked."
            goal.brief = brief
            goal.standards = statements
            goal.blueprint = {}
            goal.drafting = _keep_parent_shell(
                goal,
                {
                    "questions": questions,
                    "answers": answers,
                    "standards_confirmed": (not _statement_course(intake, statements)) or kept_paste,
                    "standards_source": source,
                },
            )
        elif stage == "blueprint":
            intake = clean_intake(goal.intake)
            if _statement_course(intake, read_statements(goal.standards)) and not drafting.get("standards_confirmed"):
                raise _fail(409, "Check the standard statements before the blueprint.")
            statements = read_statements(goal.standards)
            bounds = component_range(
                kind=goal.kind,
                minutes=goal.minutes,
                intake=intake,
                statements=statements,
            )
            goal.blueprint = assemble_blueprint(
                result,
                bounds=bounds,
                taken=taken,
                make_code=slug_code,
                statements=statements,
                matched=is_matched_curriculum(intake, statements),
                intake=intake,
                course_text=f"{goal.title}\n{goal.description or ''}",
                require_outcomes=False,
            )
            if goal.lesson_format == "items":
                goal.outcomes = []
            goal.drafting = _keep_parent_shell(
                goal,
                {
                    "questions": [],
                    "answers": list(drafting.get("answers") or []),
                    "approved": False,
                    "standards_confirmed": True,
                    "standards_source": drafting.get("standards_source") or "",
                },
            )
        elif stage == "unit":
            units = blueprint.get("units") or []
            done = int(drafting.get("units_done") or 0)
            index = done if unit is None else unit
            if not drafting.get("approved") or index != done or index >= len(units):
                raise _fail(409, f"Unit {done + 1} is the next unit to write.")
            codes = [item["code"] for item in units[index]["components"]]
            written = clean_unit(result, codes)
            drafting["units"] = {**dict(drafting.get("units") or {}), **written}
            drafting["units_done"] = done + 1
            goal.drafting = drafting
            goal.blueprint = apply_unit_mastery(blueprint, result)
        else:
            if int(drafting.get("units_done") or 0) < len(blueprint.get("units") or []):
                raise _fail(409, "Write every unit before the review.")
            statements = read_statements(goal.standards)
            fixed, notes, review = apply_review(
                result,
                blueprint=blueprint,
                descriptions=dict(drafting.get("units") or {}),
                taken=taken,
                make_code=slug_code,
                statements=statements,
                matched=is_matched_curriculum(clean_intake(goal.intake), statements),
                require_outcomes=False,
            )
            goal.blueprint = fixed
            if goal.lesson_format == "items":
                goal.outcomes = []
            drafting["units"] = notes
            drafting["review"] = review
            drafting.pop("blueprint_parts", None)
            drafting.pop("review_parts", None)
            goal.drafting = drafting
    except ValueError as exc:
        raise _fail(422, str(exc)) from exc
    db.flush()
    return pipeline_out(goal)


def save_blueprint(db: Session, goal: KcGoal, raw: object, approve: bool) -> dict:
    """The author's edited blueprint. Descriptions written for the old one are dropped."""
    if not goal.brief:
        raise _fail(409, "Write the brief first.")
    drafting = _drafting(goal)
    intake = clean_intake(goal.intake)
    if _statement_course(intake, read_statements(goal.standards)) and not drafting.get("standards_confirmed"):
        raise _fail(409, "Check the standard statements before the blueprint.")
    previous = {row["code"] for row in components_of(_blueprint(goal))}
    try:
        statements = read_statements(goal.standards)
        edited = clean_blueprint_edit(
            raw,
            taken=set(_nodes_by_code(db)),
            make_code=slug_code,
            statements=statements,
            matched=is_matched_curriculum(intake, statements),
            require_outcomes=False,
        )
    except ValueError as exc:
        raise _fail(422, str(exc)) from exc
    drafting = _drafting(goal)
    goal.blueprint = edited
    if goal.lesson_format == "items":
        goal.outcomes = []
    removed = previous - {row["code"] for row in components_of(edited)}
    if removed:
        clear_course_components(db, goal, removed)
    goal.drafting = _keep_parent_shell(
        goal,
        {
            "questions": [],
            "answers": list(drafting.get("answers") or []),
            "approved": bool(approve),
            "standards_confirmed": True,
            "standards_source": drafting.get("standards_source") or "",
        },
    )
    db.flush()
    return pipeline_out(goal)


def answer_follow_ups(db: Session, goal: KcGoal, answers: list[dict], skip: bool) -> dict:
    drafting = _drafting(goal)
    if skip:
        drafting["questions"] = []
        drafting["answers"] = []
    else:
        kept = [
            {"question": str(item.get("question") or "").strip(), "answer": str(item.get("answer") or "").strip()}
            for item in answers
        ]
        kept = [item for item in kept if item["question"] and item["answer"]]
        if not kept:
            raise _fail(422, "Answer at least one question, or skip them.")
        drafting["answers"] = kept
    goal.drafting = drafting
    db.flush()
    return pipeline_out(goal)


def save_statements(db: Session, goal: KcGoal, raw: object, confirm: bool) -> dict:
    """The author edits the statement list before the blueprint."""
    if not (goal.brief or "").strip():
        raise _fail(409, "Write the brief first.")
    try:
        statements = clean_statements(raw)
    except ValueError as exc:
        raise _fail(422, str(exc)) from exc
    intake = clean_intake(goal.intake)
    if confirm and intake["standard"] and not statements:
        raise _fail(422, "Add the statements this course should cover, or set the standard to None.")
    drafting = _drafting(goal)
    goal.standards = statements
    goal.blueprint = {}
    goal.drafting = _keep_parent_shell(
        goal,
        {
            "questions": [],
            "answers": list(drafting.get("answers") or []),
            "standards_confirmed": bool(confirm),
            "standards_source": drafting.get("standards_source") or ("pasted" if intake["standard_text"] else "recalled"),
        },
    )
    db.flush()
    return pipeline_out(goal)


def reset_pipeline(db: Session, goal: KcGoal, *, clear_components: bool = False) -> dict:
    goal.brief = ""
    goal.blueprint = {}
    goal.drafting = {}
    goal.standards = statements_from_intake(clean_intake(goal.intake))
    if clear_components:
        clear_course_components(db, goal)
    db.flush()
    return pipeline_out(goal)


def delete_unit(db: Session, goal: KcGoal, unit_index: int) -> dict:
    """Remove one blueprint unit and the pushed components that belong to it."""
    blueprint = _blueprint(goal)
    units = [dict(unit) for unit in (blueprint.get("units") or [])]
    if unit_index < 0 or unit_index >= len(units):
        raise _fail(404, "That unit is not on the course.")
    if len(units) < 2:
        raise _fail(422, "A course keeps at least one unit. Start over to clear the course.")
    removed = units.pop(unit_index)
    dropped = {str(item.get("code") or "") for item in (removed.get("components") or []) if item.get("code")}
    for unit in units:
        components = []
        for item in unit.get("components") or []:
            row = dict(item)
            row["prerequisites"] = [code for code in (row.get("prerequisites") or []) if code not in dropped]
            components.append(row)
        unit["components"] = components
    goal.blueprint = {**blueprint, "units": units}
    drafting = _drafting(goal)
    notes = dict(drafting.get("units") or {})
    for code in dropped:
        notes.pop(code, None)
    done = 0
    for unit in units:
        codes = [item.get("code") for item in unit.get("components") or []]
        if codes and all(notes.get(code) for code in codes):
            done += 1
            continue
        break
    drafting["units"] = notes
    drafting["units_done"] = done
    if done < len(units):
        drafting.pop("review", None)
    goal.drafting = drafting
    if dropped:
        clear_course_components(db, goal, dropped)
    db.flush()
    return pipeline_out(goal)


def _chat_brief(goal: KcGoal, blueprint: dict) -> str:
    count = len(components_of(blueprint))
    ending = goal.description or "use the ideas in the blueprint"
    return (
        f"This course is {goal.title} for ages {goal.audience}. "
        f"By the end the child can {ending}. "
        f"The blueprint has {count} components. "
        "The author is editing the course in chat."
    )


def _row_spec(row: dict) -> dict:
    if not isinstance(row.get("mastery_spec"), dict):
        return {}
    try:
        return parse_mastery_spec(row.get("mastery_spec"))
    except ValueError:
        return {}


def _sync_chat_components(db: Session, goal: KcGoal, blueprint: dict, descriptions: dict[str, str], changed: set[str]) -> None:
    """Create nodes for new components and update only the components the chat changed."""
    by_code = {node.code: node for node in load_targets(db, goal)}
    ordered: list[str] = []
    seen: set[str] = set()
    for row in components_of(blueprint):
        code = row["code"]
        node = by_code.get(code)
        spec = _row_spec(row)
        if node is None:
            description = descriptions.get(code, "")
            blocks = (
                []
                if goal.lesson_format == "items"
                else _blocks_for_new_component(goal, row["title"], description, [], spec)
            )
            node = KcNode(
                code=code,
                title=row["title"],
                description=description,
                standards=list(row.get("standards") or []),
                prerequisite_codes=list(row.get("prerequisites") or []),
                mastery_spec=spec,
                blocks=blocks,
            )
            db.add(node)
            db.flush()
            by_code[code] = node
            _sync_edges(db, node)
        elif code in changed:
            node.title = row["title"]
            if descriptions.get(code):
                node.description = descriptions[code]
            node.standards = list(row.get("standards") or [])
            node.prerequisite_codes = list(row.get("prerequisites") or [])
            if spec:
                node.mastery_spec = spec
            node.updated_at = _now()
            _sync_edges(db, node)
        seen.add(code)
        if str(node.id) not in ordered:
            ordered.append(str(node.id))
    removed = {code for code in by_code if code not in seen}
    if removed:
        clear_course_components(db, goal, removed)
    extras = [item for item in (goal.target_kc_ids or []) if item not in ordered]
    goal.target_kc_ids = [*ordered, *extras]
    goal.updated_at = _now()


def course_chat_prompt(db: Session, goal: KcGoal, model: str, messages: list[dict]) -> dict:
    """The prompt for one chat turn.

    A syllabus pasted in the chat is saved as source text when the course has
    none, so the reply can make one component per pasted topic.
    """
    chosen = _model(model)
    paste_limit = INTAKE_TEXT_FIELDS["source_text"]
    cleaned: list[dict] = []
    for item in messages:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        role = "user" if item.get("role") == "user" else "assistant"
        cleaned.append({"role": role, "content": content[:paste_limit]})
    if not any(item["role"] == "user" for item in cleaned):
        raise _fail(422, "Say what you want to change.")
    intake = clean_intake(goal.intake)
    if not str(intake.get("source_text") or "").strip():
        pasted = ""
        best = 0
        for item in cleaned:
            if item["role"] != "user":
                continue
            count = paste_count(item["content"], syllabus=True)
            if count >= 2 and count >= best:
                pasted = item["content"]
                best = count
        if pasted:
            intake = clean_intake({**intake, "source_text": pasted})
            goal.intake = intake
            statements = statements_from_intake(intake) or syllabus_statements(intake.get("source_text") or "")
            if statements:
                goal.standards = statements
            goal.updated_at = _now()
            db.flush()
    drafting = _drafting(goal)
    return chat_bundle(
        course=_course(goal),
        brief=goal.brief or "",
        blueprint=_blueprint(goal),
        descriptions=dict(drafting.get("units") or {}),
        statements=read_statements(goal.standards),
        components=[{"code": node.code, "title": node.title} for node in load_targets(db, goal)],
        messages=cleaned,
        model=chosen,
    )


def _chat_lock(goal: KcGoal, statements: list) -> int | None:
    return locked_paste_count(
        clean_intake(goal.intake),
        statements,
        kind=goal.kind,
        minutes=goal.minutes,
    )


def preview_chat(db: Session, goal: KcGoal, result: object) -> dict:
    """Describe a chat proposal without writing it."""
    drafting = _drafting(goal)
    try:
        statements = read_statements(goal.standards)
        proposal = interpret_chat(
            result,
            blueprint=_blueprint(goal),
            descriptions=dict(drafting.get("units") or {}),
            statements=statements,
            taken=set(_nodes_by_code(db)),
            make_code=slug_code,
            matched=is_matched_curriculum(clean_intake(goal.intake), statements),
            locked_count=_chat_lock(goal, statements),
            require_outcomes=False,
        )
    except ValueError as exc:
        raise _fail(422, str(exc)) from exc
    return {
        "reply": proposal["reply"],
        "changes": proposal["changes"],
        "changed_codes": proposal["changed_codes"],
        "blueprint": proposal["blueprint"],
    }


def apply_chat(db: Session, goal: KcGoal, result: object, *, outline_only: bool = False) -> dict:
    """Store a chat proposal. Components the proposal did not change keep their descriptions.

    An outline-only apply stores the plan and stops. It does not approve the outline
    and it does not create lesson rows.
    """
    drafting = _drafting(goal)
    try:
        statements = read_statements(goal.standards)
        proposal = interpret_chat(
            result,
            blueprint=_blueprint(goal),
            descriptions=dict(drafting.get("units") or {}),
            statements=statements,
            taken=set(_nodes_by_code(db)),
            make_code=slug_code,
            matched=is_matched_curriculum(clean_intake(goal.intake), statements),
            locked_count=_chat_lock(goal, statements),
            require_outcomes=False,
        )
    except ValueError as exc:
        raise _fail(422, str(exc)) from exc
    goal.blueprint = proposal["blueprint"]
    if goal.lesson_format == "items":
        goal.outcomes = []
    if outline_only:
        goal.drafting = _keep_parent_shell(
            goal,
            {
                "questions": [],
                "answers": list(drafting.get("answers") or []),
                "approved": False,
                "standards_confirmed": bool(drafting.get("standards_confirmed")),
                "standards_source": drafting.get("standards_source") or "",
                "units": dict(drafting.get("units") or {}),
                "units_done": int(drafting.get("units_done") or 0),
                "review": drafting.get("review"),
                "pushed": bool(drafting.get("pushed")),
            },
        )
        db.flush()
        return {"pipeline": pipeline_out(goal), "reply": proposal["reply"], "changes": proposal["changes"]}
    if not (goal.brief or "").strip():
        goal.brief = _chat_brief(goal, proposal["blueprint"])
    notes = dict(proposal["descriptions"])
    units = proposal["blueprint"]["units"]
    done = 0
    for unit in units:
        codes = [item["code"] for item in unit["components"]]
        if codes and all(notes.get(code) for code in codes):
            done += 1
            continue
        break
    review = drafting.get("review") if done == len(units) else None
    goal.drafting = _keep_parent_shell(
        goal,
        {
            "questions": [],
            "answers": list(drafting.get("answers") or []),
            "approved": True,
            "standards_confirmed": True,
            "standards_source": drafting.get("standards_source") or "",
            "units": notes,
            "units_done": done,
            "review": review,
            "pushed": True,
        },
    )
    _sync_chat_components(db, goal, proposal["blueprint"], notes, set(proposal["changed_codes"]))
    db.flush()
    return {"pipeline": pipeline_out(goal), "reply": proposal["reply"], "changes": proposal["changes"]}


_PLACEHOLDER_MARKS = (
    "The claim holds.",
    "A near miss.",
    "What do you expect to happen?",
    "A version that misses the idea.",
    "A contrasting case of the same idea.",
    "Explain it to a classmate.",
    "What would you say first?",
    "Use the same idea on a new example.",
)
_STOCK_PASSAGE_MARK = "A brass key sits on the table in the first scene."


def _block_strings(value: object, found: list[str]) -> None:
    if isinstance(value, str):
        found.append(value)
    elif isinstance(value, dict):
        for item in value.values():
            _block_strings(item, found)
    elif isinstance(value, list):
        for item in value:
            _block_strings(item, found)


def lesson_flags(blocks: object) -> dict:
    """Placeholder recipe text and the stock passage. Both can pass the readiness check."""
    found: list[str] = []
    if isinstance(blocks, list):
        for block in blocks:
            if isinstance(block, dict):
                _block_strings(block.get("data"), found)
    blob = "\n".join(found)
    return {
        "placeholder": any(mark in blob for mark in _PLACEHOLDER_MARKS),
        "stock_passage": _STOCK_PASSAGE_MARK in blob,
    }


def _lesson_row(node: KcNode) -> dict:
    spec = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
    if spec:
        from app.item_spec import done_rule_of, spec_problems

        written = not spec_problems(spec, None, done_rule_of({}))
        return {
            "id": str(node.id),
            "code": node.code,
            "title": node.title,
            "written": written,
            "placeholder": False,
            "stock_passage": False,
        }
    blocks = node.blocks if isinstance(node.blocks, list) else []
    flags = lesson_flags(blocks)
    written = bool(blocks) and not flags["placeholder"] and not flags["stock_passage"]
    return {
        "id": str(node.id),
        "code": node.code,
        "title": node.title,
        "written": written,
        "placeholder": flags["placeholder"],
        "stock_passage": flags["stock_passage"],
    }


def store_lesson(db: Session, node: KcNode, result: object) -> dict:
    """Store one model draft on this lesson. Other lessons are left as they are."""
    if not isinstance(result, dict):
        raise _fail(422, "The model reply could not be read.")
    goal, ordered = course_of_node(db, node)
    if goal.lesson_format == "items":
        from app.item_creator import clean_goals_result
        from app.item_spec import derive_claims, done_rule_of

        try:
            from app.course_maps import check_course_map, check_course_maps, known_map_ids, lesson_asks_for_map
            from app.course_outlines import accepted_outline_ids, apply_proposed_region
            from sqlalchemy.orm.attributes import flag_modified

            extra = accepted_outline_ids(goal)
            proposed = result.get("proposed_map") if isinstance(result, dict) else None
            checked_map = check_course_map(proposed, extra) if proposed else None
            catalog = check_course_maps(getattr(goal, "maps", None), extra)
            if checked_map is not None and checked_map["id"] not in {item["id"] for item in catalog}:
                catalog.append(checked_map)
                goal.maps = catalog
                flag_modified(goal, "maps")
            proposed_region = result.get("proposed_region") if isinstance(result, dict) else None
            if checked_map is None and proposed_region:
                apply_proposed_region(goal, proposed_region)
            known = known_map_ids(catalog)
            spec = clean_goals_result(
                result,
                list(goal.outcomes or []),
                done_rule_of(goal),
                audience=goal.audience,
                known_map_ids=known,
            )
            if lesson_asks_for_map(node, spec) and not spec.get("map_ids") and checked_map is not None:
                spec["map_ids"] = [checked_map["id"]]
        except ValueError as exc:
            raise _fail(422, str(exc)) from exc
        node.learning_spec = spec
        node.blocks = []
        from app.item_creator import mark_goals_drafted

        mark_goals_drafted(goal, str(node.id))
        stored = dict(node.mastery_spec) if isinstance(node.mastery_spec, dict) else {}
        claims = derive_claims(spec)
        skills = []
        for claim in claims:
            for skill in claim.get("skills") or []:
                if skill not in skills:
                    skills.append(skill)
        stored["claims"] = claims
        stored["archetype"] = stored.get("archetype") or "causal_systems"
        stored["skills"] = skills or stored.get("skills") or ["explaining"]
        stored["target_level"] = stored.get("target_level") if stored.get("target_level") in (0, 1, 2, 3) else 2
        node.mastery_spec = stored
        core = [
            item
            for item in (spec.get("outcomes") or spec.get("items") or [])
            if isinstance(item, dict) and item.get("priority") == "core"
        ]
        node.core_truth = " ".join(
            str((item.get("success") or {}).get("line") or "").strip()
            for item in core
            if str((item.get("success") or {}).get("line") or "").strip()
        )
        misconceptions = []
        for item in spec.get("outcomes") or spec.get("items") or []:
            if not isinstance(item, dict):
                continue
            for misconception in item.get("misconceptions") or []:
                if isinstance(misconception, dict) and str(misconception.get("text") or "").strip():
                    misconceptions.append({"wrong_move": str(misconception.get("text")).strip(), "broken_kc": ""})
        node.misconceptions = misconceptions
        node.updated_at = _now()
        db.flush()
        return _lesson_row(node)
    shaped, _repairs, _mix = clean_model_component(
        node,
        result,
        _other_codes(db, node, ordered),
        list(goal.allowed_block_types or []),
        audience=goal.audience,
        course_title=goal.title,
        course_description=goal.description or "",
    )
    apply_component(db, node, shaped)
    return _lesson_row(node)


def build_state(db: Session, goal: KcGoal) -> dict:
    """Lesson titles and whether each one is written. Block text stays off this response."""
    lessons = [_lesson_row(node) for node in load_targets(db, goal)]
    failed = []
    for lesson in lessons:
        reasons = []
        if lesson["placeholder"]:
            reasons.append("This lesson still has placeholder text.")
        if lesson["stock_passage"]:
            reasons.append("This lesson still has the stock passage.")
        if reasons:
            failed.append({"code": lesson["code"], "title": lesson["title"], "reasons": reasons})
    done = sum(1 for lesson in lessons if lesson["written"])
    return {
        "lessons": lessons,
        "lessons_done": done,
        "lessons_total": len(lessons),
        "final_check": bool(lessons) and done == len(lessons),
        "failed": failed,
    }


PARENT_ACTIVITY_CAP = 8


def _first_claim(node: KcNode) -> str:
    spec = node.mastery_spec if isinstance(node.mastery_spec, dict) else {}
    claims = spec.get("claims") if isinstance(spec.get("claims"), list) else []
    for claim in claims:
        if isinstance(claim, dict) and str(claim.get("id") or "").strip():
            return str(claim["id"]).strip()
    return ""


def save_lesson_activities(db: Session, node: KcNode, blocks: object) -> dict:
    """Store a hand-edited activity list. No recipe pass, and no model call."""
    from app.kc_model import derive_rubric_from_blocks
    from app.mastery import claim_ids_of
    from app.models import ALL_BLOCK_TYPES

    goal, _ordered = course_of_node(db, node)
    if goal.lesson_format == "items":
        raise _fail(422, "This lesson uses learning goals.")
    if not isinstance(blocks, list):
        raise _fail(422, "Send the lesson's activities.")
    if len(blocks) > PARENT_ACTIVITY_CAP:
        raise _fail(422, "A lesson can have up to eight activities.")
    allowed = {str(item) for item in (goal.allowed_block_types or [])}
    claim = _first_claim(node)
    kept: list[dict] = []
    for index, item in enumerate(blocks, start=1):
        if not isinstance(item, dict):
            raise _fail(422, "Each activity needs a type.")
        kind = str(item.get("type") or "").strip()
        if kind not in ALL_BLOCK_TYPES or (allowed and kind not in allowed):
            raise _fail(422, "That activity type is switched off for this course.")
        data = item.get("data") if isinstance(item.get("data"), dict) else {}
        block: dict = {
            "id": str(item.get("id") or "").strip() or f"blk_{index}",
            "type": kind,
            "data": dict(data),
        }
        tags = claim_ids_of(item)
        if not tags and claim:
            tags = [claim]
        if tags:
            block["claim_ids"] = tags
        kept.append(block)
    node.blocks = kept
    node.rubric = [line for line in derive_rubric_from_blocks(kept) if line]
    node.updated_at = _now()
    goal.ready = False
    from app.parent_courses import keep_parent_course_live

    keep_parent_course_live(db, goal)
    db.flush()
    return {"id": str(node.id), "count": len(kept), "blocks": kept, "ready": bool(goal.ready)}


def set_lesson_type(db: Session, node: KcNode, archetype: str) -> dict:
    """Save a new lesson type. The activities stay until a rewrite stores new ones."""
    from app.mastery import ARCHETYPES, assign_mastery_spec

    goal, _ordered = course_of_node(db, node)
    if goal.lesson_format == "items":
        raise _fail(422, "This lesson uses learning goals.")
    chosen = str(archetype or "").strip()
    if chosen not in ARCHETYPES:
        raise _fail(422, "Choose one of the five lesson types.")
    stored = dict(node.mastery_spec) if isinstance(node.mastery_spec, dict) else {}
    stored["archetype"] = chosen
    spec = assign_mastery_spec(stored, title=node.title, summary=node.description or "")
    node.mastery_spec = spec
    node.updated_at = _now()
    db.flush()
    return {
        "id": str(node.id),
        "archetype": spec["archetype"],
        "claims": spec["claims"],
    }


def _course_nodes(db: Session, goal: KcGoal) -> list[KcNode]:
    return load_targets(db, goal)


def _node_on_course(nodes: list[KcNode], node_id: str) -> KcNode:
    wanted = str(node_id or "").strip()
    for node in nodes:
        if str(node.id) == wanted:
            return node
    raise _fail(404, "That lesson is not on this course.")


def _switched_off(goal: KcGoal, blocks: object) -> list[str]:
    allowed = {str(item) for item in (goal.allowed_block_types or [])}
    if not allowed:
        return []
    found: list[str] = []
    if not isinstance(blocks, list):
        return found
    for block in blocks:
        if not isinstance(block, dict):
            continue
        kind = str(block.get("type") or "").strip()
        if kind and kind not in allowed and kind not in found:
            found.append(kind)
    return found


def _block_copy(blocks: object) -> list:
    import copy

    return copy.deepcopy(blocks) if isinstance(blocks, list) else []


def refine_state(goal: KcGoal) -> dict:
    """Which lessons can be undone. The saved activities stay off this response."""
    drafting = _drafting(goal)
    undo = drafting.get("refine_undo") if isinstance(drafting.get("refine_undo"), dict) else {}
    return {"undo": [key for key, value in undo.items() if isinstance(value, list)]}


def _remember_refine(goal: KcGoal, node: KcNode) -> None:
    drafting = _drafting(goal)
    undo = dict(drafting.get("refine_undo") or {})
    undo[str(node.id)] = _block_copy(node.blocks)
    drafting["refine_undo"] = undo
    goal.drafting = _keep_parent_shell(goal, drafting)


def preview_refine(db: Session, goal: KcGoal, scope: str, node_id: str, message: str, proposal: object) -> dict:
    """Show a refine proposal. This does not change any lesson."""
    if goal.lesson_format == "items":
        raise _fail(422, "This lesson uses learning goals.")
    if scope not in ("lesson", "course"):
        raise _fail(422, "Choose this lesson or every lesson.")
    if not isinstance(proposal, dict):
        raise _fail(422, "The model reply could not be read.")
    nodes = _course_nodes(db, goal)
    by_code = {node.code: node for node in nodes}
    summary = str(proposal.get("summary") or proposal.get("discussion") or message or "").strip()
    lessons: list[dict] = []
    if scope == "lesson":
        node = _node_on_course(nodes, node_id)
        blocks = proposal.get("blocks")
        if not isinstance(blocks, list) or not blocks:
            raise _fail(422, "The new lesson needs its activities.")
        lessons.append(
            {
                "id": str(node.id),
                "code": node.code,
                "title": node.title,
                "change": summary,
                "blocks": _block_copy(blocks),
                "switched_off": _switched_off(goal, blocks),
            }
        )
    else:
        rows = proposal.get("lessons")
        if not isinstance(rows, list) or not rows:
            raise _fail(422, "Say what would change in each lesson.")
        for row in rows:
            if not isinstance(row, dict):
                continue
            node = by_code.get(str(row.get("code") or "").strip())
            if node is None:
                raise _fail(422, "That lesson is not on this course.")
            raw_blocks = row.get("blocks")
            blocks = _block_copy(raw_blocks) if isinstance(raw_blocks, list) and raw_blocks else None
            lessons.append(
                {
                    "id": str(node.id),
                    "code": node.code,
                    "title": node.title,
                    "change": str(row.get("change") or "").strip(),
                    "blocks": blocks,
                    "switched_off": _switched_off(goal, blocks or []),
                }
            )
        if not lessons:
            raise _fail(422, "Say what would change in each lesson.")
    return {"scope": scope, "summary": summary, "lessons": lessons}


def apply_refine(db: Session, node: KcNode, blocks: object) -> dict:
    """Store a refined lesson and keep every activity, including a second of the same type."""
    goal, _ordered = course_of_node(db, node)
    if goal.lesson_format == "items":
        raise _fail(422, "This lesson uses learning goals.")
    _remember_refine(goal, node)
    db.flush()
    saved = save_lesson_activities(db, node, blocks)
    saved["undo"] = True
    return saved


def undo_refine(db: Session, node: KcNode) -> dict:
    """Put back the activities from before the last refine of this lesson."""
    goal, _ordered = course_of_node(db, node)
    if goal.lesson_format == "items":
        raise _fail(422, "This lesson uses learning goals.")
    drafting = _drafting(goal)
    undo = dict(drafting.get("refine_undo") or {})
    previous = undo.get(str(node.id))
    if not isinstance(previous, list):
        raise _fail(422, "There is nothing to undo on this lesson.")
    saved = save_lesson_activities(db, node, previous)
    undo.pop(str(node.id), None)
    drafting = _drafting(goal)
    drafting["refine_undo"] = undo
    goal.drafting = _keep_parent_shell(goal, drafting)
    db.flush()
    saved["undo"] = False
    return saved


def allow_activity_type(db: Session, goal: KcGoal, kind: str) -> dict:
    """Switch on one activity type for this course."""
    from app.models import ALL_BLOCK_TYPES

    chosen = str(kind or "").strip()
    if chosen not in ALL_BLOCK_TYPES:
        raise _fail(422, "That activity type is not one this course can use.")
    current = [str(item) for item in (goal.allowed_block_types or []) if str(item) in ALL_BLOCK_TYPES]
    if chosen not in current:
        current.append(chosen)
    goal.allowed_block_types = current
    db.flush()
    return {"allowed_block_types": current}


def refine_prompt(db: Session, goal: KcGoal, scope: str, node_id: str, message: str, model: str) -> dict:
    """The prompt for a refine proposal. No lesson is written."""
    if goal.lesson_format == "items":
        raise _fail(422, "This lesson uses learning goals.")
    text = " ".join(str(message or "").split())
    if not text:
        raise _fail(422, "Say what should change.")
    if scope not in ("lesson", "course"):
        raise _fail(422, "Choose this lesson or every lesson.")
    chosen = _model(model)
    nodes = _course_nodes(db, goal)
    if not nodes:
        raise _fail(422, "Write the lessons before asking for a change.")
    open_node = _node_on_course(nodes, node_id) if str(node_id or "").strip() else nodes[0]
    if scope == "lesson":
        from app.kc import creator_prompt_for

        bundle = creator_prompt_for(db, open_node, text, chosen, list(goal.allowed_block_types or []))
        system = str(bundle.get("system_prompt") or "")
        system = system.replace(
            "Return an ordered blocks[] array of 1 to 6 blocks using only the allowed block types, "
            "the outline in the outline field, the core_truth, misconceptions, prerequisites, and encompasses.",
            "Return an ordered blocks[] array of 1 to 8 blocks using only the allowed block types. "
            "Keep every activity the message adds, including a second activity of the same type. "
            "Also return the outline, the core truth, misconceptions, prerequisites, and encompasses.",
        )
        system += (
            "\nThis is a revision of the activities already on the lesson. "
            "Revise only what the message asks for. Return the full activity list. "
            "If the message adds two questions, return both. Do not keep only one activity of a type. "
            "A lesson can have at most eight activities."
        )
        bundle["system_prompt"] = system
        bundle["user_prompt"] = text
        return bundle
    from app.kc_model import _block_item_schema

    codes = [node.code for node in nodes]
    block_items = _block_item_schema(list(goal.allowed_block_types or []))
    lines = [
        "You plan a change to the activities in a course. Nothing is saved yet.",
        f"Course: {goal.title}.",
        f"The open lesson is {open_node.code} ({open_node.title}). Write its full new blocks.",
        "For every other lesson that should change, write one sentence in change and an empty blocks array.",
        "Leave a lesson out when it should stay as it is.",
        "A lesson can have at most eight activities. Two questions of the same type both stay.",
        "The parent's request:",
        text,
        "Lessons:",
    ]
    for node in nodes:
        kinds = ", ".join(
            str(block.get("type")) for block in (node.blocks or []) if isinstance(block, dict)
        ) or "none"
        lines.append(f"- {node.code}: {node.title}. Activities: {kinds}.")
    return {
        "model": chosen,
        "system_prompt": "\n".join(lines),
        "user_prompt": text,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "summary": {"type": "string"},
                "lessons": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "code": {"type": "string", "enum": codes},
                            "change": {"type": "string"},
                            "blocks": {"type": "array", "items": block_items},
                        },
                        "required": ["code", "change", "blocks"],
                    },
                },
            },
            "required": ["summary", "lessons"],
        },
    }


PARENT_BUILD_KEY = "parent_build"


def _parent_run(goal: KcGoal) -> dict:
    drafting = goal.drafting if isinstance(goal.drafting, dict) else {}
    run = drafting.get(PARENT_BUILD_KEY)
    return dict(run) if isinstance(run, dict) else {}


def _save_parent_run(goal: KcGoal, run: dict) -> None:
    drafting = _drafting(goal)
    drafting[PARENT_BUILD_KEY] = run
    goal.drafting = _keep_parent_shell(goal, drafting)


def _lesson_rows(db: Session, goal: KcGoal) -> list[dict]:
    return [_lesson_row(node) for node in load_targets(db, goal)]


def _public_run(run: dict, rows: list[dict]) -> dict:
    written = {row["id"] for row in rows if row["written"]}
    pending = [{"id": row["id"], "code": row["code"], "title": row["title"]} for row in rows if row["id"] not in written]
    status = str(run.get("status") or "idle")
    if status not in {"running", "stopped", "done", "idle"}:
        status = "idle"
    unit = run.get("unit")
    failed = run.get("failed_unit")
    return {
        "status": status,
        "model": str(run.get("model") or ""),
        "note": str(run.get("note") or ""),
        "step": str(run.get("step") or ""),
        "unit": unit if isinstance(unit, int) else None,
        "writing": [str(item) for item in run.get("writing") or [] if item],
        "finished": [row["id"] for row in rows if row["id"] in written],
        "pending": pending,
        "failed_unit": failed if isinstance(failed, int) else None,
        "failed_check": bool(run.get("failed_check")),
    }


def parent_build_view(db: Session, goal: KcGoal) -> dict:
    """The saved build, without lesson text. A written lesson is finished even if the page is gone."""
    return _public_run(_parent_run(goal), _lesson_rows(db, goal))


def start_parent_build(db: Session, goal: KcGoal, model: str) -> dict:
    """Remember a running build. Lessons that are already written are finished, and none are rewritten."""
    chosen = _model(model)
    rows = _lesson_rows(db, goal)
    pending = [row for row in rows if not row["written"]]
    previous = _parent_run(goal)
    run = {
        "status": "done" if rows and not pending else "running",
        "model": chosen,
        "note": "",
        "step": "",
        "unit": None,
        "writing": [],
        "finished": [row["id"] for row in rows if row["written"]],
        "failed_unit": None,
        "failed_check": False,
    }
    if previous.get("status") == "done" and run["status"] == "done":
        run["model"] = str(previous.get("model") or chosen)
    _save_parent_run(goal, run)
    return parent_build_view(db, goal)


def resume_parent_build(db: Session, goal: KcGoal) -> dict:
    """Continue a stopped build from the saved row. This writes no lesson."""
    run = _parent_run(goal)
    if not run:
        return parent_build_view(db, goal)
    if run.get("status") == "stopped":
        rows = _lesson_rows(db, goal)
        run["status"] = "done" if rows and all(row["written"] for row in rows) else "running"
        run["note"] = ""
        run["step"] = ""
        run["writing"] = []
        run["failed_unit"] = None
        run["failed_check"] = False
        run["finished"] = [row["id"] for row in rows if row["written"]]
        _save_parent_run(goal, run)
    return parent_build_view(db, goal)


def stop_parent_build(db: Session, goal: KcGoal, note: str, failed_unit: int | None = None) -> dict:
    """Pause or record a failure. The finished list stays, and no lesson is rewritten."""
    run = _parent_run(goal)
    if not run or run.get("status") == "done":
        return parent_build_view(db, goal)
    failed_check = run.get("step") == "review" and bool(note)
    remembered_unit = failed_unit if run.get("step") == "unit" else None
    run["status"] = "stopped"
    run["note"] = str(note or "")[:500]
    run["failed_check"] = failed_check
    run["failed_unit"] = remembered_unit
    run["step"] = ""
    run["writing"] = []
    run["unit"] = None
    _save_parent_run(goal, run)
    return parent_build_view(db, goal)


def park_parent_build(db: Session, goal: KcGoal) -> dict:
    """Nothing can run yet. Leave the row idle so a restart does not pick it up."""
    run = _parent_run(goal)
    if not run or run.get("status") in {"done", "stopped"}:
        return parent_build_view(db, goal)
    run["status"] = "idle"
    run["note"] = ""
    run["step"] = ""
    run["writing"] = []
    run["unit"] = None
    run["failed_unit"] = None
    run["failed_check"] = False
    _save_parent_run(goal, run)
    return parent_build_view(db, goal)


def mark_parent_build(db: Session, goal: KcGoal, step: str, unit: int | None, writing: list[str]) -> dict:
    run = _parent_run(goal)
    if run.get("status") != "running":
        return parent_build_view(db, goal)
    run["step"] = step if step in {"unit", "review", "push", "lessons"} else ""
    run["unit"] = unit if isinstance(unit, int) else None
    run["writing"] = [str(item) for item in writing if item][:8]
    _save_parent_run(goal, run)
    return parent_build_view(db, goal)


def finish_parent_build(db: Session, goal: KcGoal) -> dict:
    run = _parent_run(goal)
    if run.get("status") != "running":
        return parent_build_view(db, goal)
    rows = _lesson_rows(db, goal)
    if not rows or any(not row["written"] for row in rows):
        return parent_build_view(db, goal)
    run["status"] = "done"
    run["note"] = ""
    run["step"] = ""
    run["unit"] = None
    run["writing"] = []
    run["finished"] = [row["id"] for row in rows]
    run["failed_unit"] = None
    run["failed_check"] = False
    _save_parent_run(goal, run)
    return parent_build_view(db, goal)


def accept_parent_build_lesson(db: Session, goal: KcGoal, node_id: str, result: object) -> dict:
    """Store one lesson that is not finished yet. A finished lesson is refused and left unchanged."""
    try:
        wanted = str(uuid.UUID(str(node_id)))
    except (ValueError, TypeError, AttributeError) as exc:
        raise _fail(404, "That lesson is not on this course.") from exc
    node = next((item for item in load_targets(db, goal) if str(item.id) == wanted), None)
    if node is None:
        raise _fail(404, "That lesson is not on this course.")
    row = _lesson_row(node)
    if row["written"]:
        raise _fail(409, "That lesson is already written.")
    remembered = _parent_run(goal)
    stored = store_lesson(db, node, result)
    run = _parent_run(goal) or remembered
    done = [str(item) for item in (run.get("finished") or [])]
    if stored["written"] and stored["id"] not in done:
        done.append(stored["id"])
    run["finished"] = done
    run["writing"] = [item for item in (run.get("writing") or []) if str(item) != stored["id"]]
    rows = _lesson_rows(db, goal)
    if rows and all(item["written"] for item in rows):
        run["status"] = "done"
        run["step"] = ""
        run["writing"] = []
        run["unit"] = None
    _save_parent_run(goal, run)
    return stored


def active_parent_builds(db: Session) -> dict:
    """Course ids whose build is still running, so a restarted server can continue them."""
    from sqlalchemy import select

    ids: list[str] = []
    for goal in db.scalars(select(KcGoal)):
        drafting = goal.drafting if isinstance(goal.drafting, dict) else {}
        run = drafting.get(PARENT_BUILD_KEY)
        if isinstance(run, dict) and run.get("status") == "running":
            ids.append(str(goal.id))
    return {"courses": ids}
