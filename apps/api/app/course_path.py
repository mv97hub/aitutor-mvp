"""Course Path Compiler & Sanitized Unit Guidebook DTOs (DFA-04).

Transforms flat `KcGoal` targets + optional `blueprint["units"]` into a
Duolingo-style Winding Path (`path_units`) with zero LLM calls and strict
spoiler sanitization (`DFA-GATE-SPOILER`).
"""

from __future__ import annotations

import uuid
from sqlalchemy.orm import Session

from app.kc_placement import build_course_dag
from app.models import KcGoal, KcNode, Student

THEME_PALETTES: tuple[str, ...] = (
    "emerald",
    "sapphire",
    "amber",
    "violet",
    "coral",
    "teal",
)


def _clean(val: object) -> str:
    return str(val or "").strip()


def group_course_units(db: Session, goal: KcGoal, targets: list[KcNode]) -> list[dict]:
    """Group target `KcNode`s into ordered curriculum units, preserving topological order within each unit."""
    dag = build_course_dag(db, targets)
    topo_rank = {nid: idx for idx, nid in enumerate(dag.ordered_ids)}
    by_code = {node.code: node for node in targets}

    bp = goal.blueprint if isinstance(goal.blueprint, dict) else {}
    raw_units = bp.get("units") if isinstance(bp.get("units"), list) else []

    assigned_ids: set[uuid.UUID] = set()
    groups: list[dict] = []

    for u_idx, raw_u in enumerate(raw_units):
        if not isinstance(raw_u, dict):
            continue
        comp_rows = raw_u.get("components") if isinstance(raw_u.get("components"), list) else []
        u_nodes: list[KcNode] = []
        for comp in comp_rows:
            code = _clean(comp.get("code") if isinstance(comp, dict) else comp)
            node = by_code.get(code)
            if node is not None and node.id not in assigned_ids:
                u_nodes.append(node)
                assigned_ids.add(node.id)
        if not u_nodes:
            continue
        u_nodes.sort(key=lambda n: topo_rank.get(n.id, 9999))
        groups.append(
            {
                "title": _clean(raw_u.get("title")) or f"Unit {len(groups) + 1}",
                "description": _clean(raw_u.get("summary") or raw_u.get("description")),
                "nodes": u_nodes,
            }
        )

    leftover = [node for node in targets if node.id not in assigned_ids]
    leftover.sort(key=lambda n: topo_rank.get(n.id, 9999))
    if leftover:
        if not groups:
            # Chunk flat courses into bite-sized units of up to 4 stages so every course has clear landmarks.
            chunk_size = 4
            for idx in range(0, len(leftover), chunk_size):
                chunk = leftover[idx : idx + chunk_size]
                u_num = len(groups) + 1
                title = (
                    goal.title
                    if len(leftover) <= chunk_size
                    else f"Unit {u_num}: {chunk[0].title}"
                )
                groups.append(
                    {
                        "title": title,
                        "description": _clean(goal.description),
                        "nodes": chunk,
                    }
                )
        else:
            groups[-1]["nodes"].extend(leftover)

    return groups


def _compile_unit_guidebook(nodes: list[KcNode]) -> dict:
    """Build a learner-safe upfront Unit Guidebook strictly from non-spoiler fields (`DFA-GATE-SPOILER`)."""
    core_ideas: list[dict] = []
    explanation_cards: list[dict] = []
    worked_examples: list[dict] = []
    watch_out_for: list[str] = []

    for node in nodes:
        truth = _clean(node.core_truth)
        if truth:
            core_ideas.append(
                {
                    "kc_id": str(node.id),
                    "title": node.title,
                    "summary": truth,
                }
            )
        for item in node.misconceptions or []:
            if not isinstance(item, dict):
                continue
            # NEVER read or include `broken_kc` — only learner-friendly `wrong_move`.
            wrong = _clean(item.get("wrong_move"))
            if wrong and wrong not in watch_out_for:
                watch_out_for.append(wrong)

        spec = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
        outcomes = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else []
        for outcome in outcomes:
            if not isinstance(outcome, dict):
                continue
            title = _clean(outcome.get("text"))
            success = outcome.get("success") if isinstance(outcome.get("success"), dict) else {}
            line = _clean(success.get("line"))
            if title or line:
                explanation_cards.append(
                    {
                        "stage_title": node.title,
                        "title": title or node.title,
                        "explanation": line,
                        "analogy": "",
                    }
                )
        blocks = node.blocks if isinstance(node.blocks, list) else []
        for block in blocks:
            if not isinstance(block, dict):
                continue
            btype = _clean(block.get("type"))
            data = block.get("data") if isinstance(block.get("data"), dict) else {}

            if btype == "explanation":
                raw_topics = data.get("topics") if isinstance(data.get("topics"), list) else []
                for topic in raw_topics:
                    if not isinstance(topic, dict):
                        continue
                    t_title = _clean(topic.get("title"))
                    t_exp = _clean(topic.get("explanation"))
                    t_analogy = _clean(topic.get("examples_or_analogies"))
                    if t_title or t_exp:
                        explanation_cards.append(
                            {
                                "stage_title": node.title,
                                "title": t_title or node.title,
                                "explanation": t_exp,
                                "analogy": t_analogy,
                            }
                        )
            elif btype == "worked_example":
                problem = _clean(data.get("problem_statement"))
                raw_steps = data.get("steps") if isinstance(data.get("steps"), list) else []
                try:
                    faded_idx = int(data.get("faded_step_index", -1))
                except (TypeError, ValueError):
                    faded_idx = -1
                safe_steps: list[str] = []
                for idx, step_item in enumerate(raw_steps):
                    if idx == faded_idx:
                        safe_steps.append(f"Step {idx + 1}: [You'll solve this step in Stage!]")
                        continue
                    text = (
                        _clean(step_item.get("step_text"))
                        if isinstance(step_item, dict)
                        else _clean(step_item)
                    )
                    if text:
                        safe_steps.append(text)
                if problem and safe_steps:
                    worked_examples.append(
                        {
                            "stage_title": node.title,
                            "problem_statement": problem,
                            "steps": safe_steps,
                        }
                    )

    return {
        "core_ideas": core_ideas,
        "explanation_cards": explanation_cards,
        "worked_examples": worked_examples,
        "watch_out_for": watch_out_for,
    }


def _can_do_for_nodes(nodes: list[KcNode]) -> list[str]:
    statements: list[str] = []
    for node in nodes:
        mspec = node.mastery_spec if isinstance(node.mastery_spec, dict) else {}
        claims = mspec.get("claims") if isinstance(mspec.get("claims"), list) else []
        added = False
        for claim in claims:
            if not isinstance(claim, dict):
                continue
            stmt = _clean(claim.get("statement"))
            if stmt and stmt not in statements:
                statements.append(stmt)
                added = True
        if not added and node.title and node.title not in statements:
            statements.append(f"Explain and apply {node.title}")
    return statements[:5]


def crown_tier_for_unit_row(unit_row: dict, node: KcNode | None = None) -> str:
    """Compute Crown tier (`none` | `silver_guided` | `gold_independent`) with `DFA-GATE-RIGOR` enforcement."""
    if _clean(unit_row.get("status")) != "completed":
        return "none"
    if _clean(unit_row.get("mastery")) != "known":
        return "silver_guided"
    if int(unit_row.get("revealed_blocks_count") or 0) > 0:
        return "silver_guided"
    res = unit_row.get("result") if isinstance(unit_row.get("result"), dict) else {}
    reqs = res.get("requirements") if isinstance(res.get("requirements"), list) else []
    if reqs:
        assessed = [r for r in reqs if isinstance(r, dict) and _clean(r.get("role")) == "assessed"]
        if any(_clean(r.get("observation")) != "independent" for r in assessed):
            return "silver_guided"
    goals = res.get("goals") if isinstance(res.get("goals"), dict) else {}
    if goals and any(isinstance(row, dict) and row.get("with_help") for row in goals.values()):
        return "silver_guided"
    del node
    return "gold_independent"


def compile_course_path(
    db: Session,
    goal: KcGoal,
    student: Student,
    *,
    targets: list[KcNode],
    unit_rows: list[dict],
    cards: list[dict],
    warmups_due: list[dict],
    course_complete: bool,
    placement_state: dict | None = None,
) -> list[dict]:
    """Compile Duolingo-style `path_units` for `GET /kc/tutor/courses/{course_id}`."""
    del student
    if not targets:
        return []

    grouped = group_course_units(db, goal, targets)
    row_by_id = {str(u.get("id")): u for u in unit_rows if isinstance(u, dict)}
    title_by_code = {str(u.get("code")): str(u.get("title") or u.get("code")) for u in unit_rows if isinstance(u, dict)}
    warmup_by_kc = {str(w.get("kc_id")): w for w in (warmups_due or []) if isinstance(w, dict)}
    patch_card = next((c for c in (cards or []) if isinstance(c, dict) and c.get("role") == "patch"), None)
    unit_jumps = (placement_state or {}).get("unit_jumps") if isinstance(placement_state, dict) else {}
    if not isinstance(unit_jumps, dict):
        unit_jumps = {}

    patch_inserted = False
    path_units: list[dict] = []

    for u_idx, group in enumerate(grouped):
        u_nodes: list[KcNode] = group["nodes"]
        palette = THEME_PALETTES[u_idx % len(THEME_PALETTES)]
        stones: list[dict] = []

        if u_idx == 0:
            stones.append(
                {
                    "id": f"pre-exam-{goal.id}",
                    "kc_id": None,
                    "code": "pre_exam",
                    "title": "Optional Baseline Check",
                    "stone_type": "pre_exam",
                    "status": "not_started",
                    "child_status": "Up Next",
                    "crown_tier": "none",
                    "freshness_pct": 100,
                    "needs_warmup": False,
                    "ring_segments": {"done": 0, "total": 1},
                    "prerequisite_titles": [],
                    "stars": 0,
                }
            )

        for n_pos, node in enumerate(u_nodes):
            nid_str = str(node.id)
            urow = row_by_id.get(nid_str, {})
            status = _clean(urow.get("status")) or "not_started"
            child_status = _clean(urow.get("child_status")) or "Up Next"

            # Inject active remedial patch stone directly ahead of the active frontier stone
            if (
                not patch_inserted
                and patch_card is not None
                and child_status in {"In Progress", "Up Next"}
            ):
                patch_inserted = True
                stones.append(
                    {
                        "id": str(patch_card["id"]),
                        "kc_id": str(patch_card["id"]),
                        "code": str(patch_card.get("code") or "patch"),
                        "title": str(patch_card.get("title") or "Foundation Boost"),
                        "stone_type": "patch",
                        "status": "not_started",
                        "child_status": "Up Next",
                        "crown_tier": "none",
                        "freshness_pct": 100,
                        "needs_warmup": False,
                        "ring_segments": {"done": 0, "total": 1},
                        "prerequisite_titles": [],
                        "reason": str(patch_card.get("reason") or ""),
                        "stars": 0,
                    }
                )

            mspec = node.mastery_spec if isinstance(node.mastery_spec, dict) else {}
            is_synthesis = (
                _clean(mspec.get("archetype")) == "normative_synthesis"
                or _clean(node.kc_type) == "synthesis"
                or (len(u_nodes) >= 3 and n_pos == len(u_nodes) - 1 and bool(mspec.get("claims")))
            )
            rs_val = urow.get("retrieval_strength")
            freshness_pct = (
                round(100 * float(rs_val))
                if isinstance(rs_val, (int, float))
                else (100 if status == "completed" else 0)
            )
            prereq_titles = [
                title_by_code.get(code, code)
                for code in (urow.get("prerequisite_codes") or [])
                if code
            ]
            done_seg = int(urow.get("depth_rungs") or urow.get("shown_outcomes") or 0)
            total_seg = max(int(urow.get("depth_rungs_total") or urow.get("total_outcomes") or 1), 1)
            crown = crown_tier_for_unit_row(urow, node)

            stones.append(
                {
                    "id": nid_str,
                    "kc_id": nid_str,
                    "code": node.code,
                    "title": node.title,
                    "stone_type": "synthesis" if is_synthesis else "concept",
                    "status": status,
                    "child_status": child_status,
                    "crown_tier": crown,
                    "freshness_pct": freshness_pct,
                    "needs_warmup": bool(urow.get("needs_warmup")) or (nid_str in warmup_by_kc),
                    "ring_segments": {"done": done_seg, "total": total_seg},
                    "prerequisite_titles": prereq_titles,
                    "stars": int(urow.get("depth_rungs") or urow.get("shown_outcomes") or 0) * 10,
                }
            )

        if u_idx == len(grouped) - 1:
            stones.append(
                {
                    "id": f"post-exam-{goal.id}",
                    "kc_id": None,
                    "code": "post_exam",
                    "title": "Final Mastery Challenge",
                    "stone_type": "post_exam",
                    "status": "completed" if False else "not_started",
                    "child_status": "Up Next" if course_complete else "Locked",
                    "crown_tier": "none",
                    "freshness_pct": 100,
                    "needs_warmup": False,
                    "ring_segments": {"done": 1 if course_complete else 0, "total": 1},
                    "prerequisite_titles": ["Complete all course stages to unlock"],
                    "stars": 0,
                }
            )

        concept_stones = [s for s in stones if s["stone_type"] in {"concept", "synthesis"}]
        first_locked = bool(concept_stones and concept_stones[0]["child_status"] == "Locked")
        jump_record = unit_jumps.get(str(u_idx)) if isinstance(unit_jumps.get(str(u_idx)), dict) else {}
        already_failed = jump_record.get("status") == "completed" and not bool(jump_record.get("unlocked"))

        path_units.append(
            {
                "unit_index": u_idx,
                "unit_id": f"{goal.id}:unit:{u_idx}",
                "title": group["title"],
                "description": group["description"],
                "theme_palette": palette,
                "can_do_statements": _can_do_for_nodes(u_nodes),
                "guidebook": _compile_unit_guidebook(u_nodes),
                "jump_here_eligible": bool(u_idx > 0 and first_locked and not already_failed),
                "completed_stones": sum(1 for s in concept_stones if s["status"] == "completed"),
                "total_stones": len(concept_stones),
                "stones": stones,
            }
        )

    return path_units
