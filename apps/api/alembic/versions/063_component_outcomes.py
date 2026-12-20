"""Convert goals lessons to component outcomes, and clear course outcomes.

Version 1 specs store items with a statement and child text. Version 2 stores
outcomes, each one sentence, plus key items. Course-level outcomes become an
empty list. A downgrade rebuilds version 1 lesson specs from the outcomes; it
does not restore the old course outcomes.

Revision ID: 063_component_outcomes
Revises: 062_studio_luna_default
Create Date: 2026-12-20
"""

from typing import Sequence, Union
import json

from alembic import op
import sqlalchemy as sa

revision: str = "063_component_outcomes"
down_revision: Union[str, Sequence[str], None] = "062_studio_luna_default"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _as_dict(raw: object) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def upgrade() -> None:
    from app.item_spec import store_spec

    bind = op.get_bind()
    goals = list(
        bind.execute(
            sa.text("SELECT id, lesson_format, target_kc_ids FROM kc_goals")
        ).mappings()
    )
    goals_ids: set[str] = set()
    node_ids: set[str] = set()
    for goal in goals:
        if str(goal.get("lesson_format") or "") != "items":
            continue
        goals_ids.add(str(goal["id"]))
        raw_ids = goal.get("target_kc_ids")
        ids = raw_ids if isinstance(raw_ids, list) else []
        if isinstance(raw_ids, str) and raw_ids.strip():
            try:
                parsed = json.loads(raw_ids)
            except json.JSONDecodeError:
                parsed = []
            ids = parsed if isinstance(parsed, list) else []
        for node_id in ids:
            if node_id:
                node_ids.add(str(node_id))

    nodes = list(bind.execute(sa.text("SELECT id, learning_spec FROM kc_nodes")).mappings())
    for node in nodes:
        spec = _as_dict(node.get("learning_spec"))
        node_id = str(node["id"])
        looks_like_goals = bool(spec.get("items") or spec.get("outcomes") or spec.get("version") in (1, 2))
        if node_id not in node_ids and not looks_like_goals:
            continue
        if not spec:
            continue
        converted = store_spec(spec)
        bind.execute(
            sa.text("UPDATE kc_nodes SET learning_spec = CAST(:spec AS JSON) WHERE id = :id"),
            {"spec": json.dumps(converted), "id": node["id"]},
        )

    if goals_ids:
        bind.execute(sa.text("UPDATE kc_goals SET outcomes = CAST(:outcomes AS JSON) WHERE lesson_format = 'items'"), {"outcomes": "[]"})


def downgrade() -> None:
    from app.item_spec import downgrade_spec

    bind = op.get_bind()
    nodes = list(bind.execute(sa.text("SELECT id, learning_spec FROM kc_nodes")).mappings())
    for node in nodes:
        spec = _as_dict(node.get("learning_spec"))
        if spec.get("version") != 2 and not spec.get("outcomes"):
            continue
        restored = downgrade_spec(spec)
        bind.execute(
            sa.text("UPDATE kc_nodes SET learning_spec = CAST(:spec AS JSON) WHERE id = :id"),
            {"spec": json.dumps(restored), "id": node["id"]},
        )
    # Course outcomes stay empty. The upgrade does not keep a copy of that list.
