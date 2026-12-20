"""Store Basic, Deeper, and Expert lines, plus a finish depth, on goals lessons.

Each outcome keeps its grading line and gains basic, deeper, and expert. The
current grading line is copied into basic. Deeper and expert stay empty until a
later redraft. Key items become objects with text and the same three lines.
Finish depth starts from the course audience. Block lessons are left alone.

A downgrade restores string key items and drops the new fields. It does not
rebuild version 1 specs.

Revision ID: 064_depth_lines
Revises: 063_component_outcomes
Create Date: 2026-12-20
"""

from typing import Sequence, Union
import json

from alembic import op
import sqlalchemy as sa

revision: str = "064_depth_lines"
down_revision: Union[str, Sequence[str], None] = "063_component_outcomes"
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


def _id_list(raw: object) -> list:
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def upgrade() -> None:
    from app.item_spec import store_spec

    bind = op.get_bind()
    goals = list(
        bind.execute(
            sa.text("SELECT id, audience, lesson_format, target_kc_ids FROM kc_goals")
        ).mappings()
    )
    node_audience: dict[str, str] = {}
    node_ids: set[str] = set()
    for goal in goals:
        if str(goal.get("lesson_format") or "") != "items":
            continue
        audience = str(goal.get("audience") or "")
        for node_id in _id_list(goal.get("target_kc_ids")):
            if node_id:
                key = str(node_id)
                node_ids.add(key)
                node_audience[key] = audience

    nodes = list(bind.execute(sa.text("SELECT id, learning_spec FROM kc_nodes")).mappings())
    for node in nodes:
        spec = _as_dict(node.get("learning_spec"))
        node_id = str(node["id"])
        looks_like_goals = bool(spec.get("items") or spec.get("outcomes") or spec.get("version") in (1, 2))
        if node_id not in node_ids and not looks_like_goals:
            continue
        if not spec:
            continue
        converted = store_spec(spec, audience=node_audience.get(node_id))
        bind.execute(
            sa.text("UPDATE kc_nodes SET learning_spec = CAST(:spec AS JSON) WHERE id = :id"),
            {"spec": json.dumps(converted), "id": node["id"]},
        )


def downgrade() -> None:
    from app.item_spec import strip_depth_fields

    bind = op.get_bind()
    nodes = list(bind.execute(sa.text("SELECT id, learning_spec FROM kc_nodes")).mappings())
    for node in nodes:
        spec = _as_dict(node.get("learning_spec"))
        if not spec:
            continue
        if spec.get("version") not in (1, 2) and not spec.get("outcomes") and not spec.get("items"):
            continue
        restored = strip_depth_fields(spec)
        if not restored:
            continue
        bind.execute(
            sa.text("UPDATE kc_nodes SET learning_spec = CAST(:spec AS JSON) WHERE id = :id"),
            {"spec": json.dumps(restored), "id": node["id"]},
        )
