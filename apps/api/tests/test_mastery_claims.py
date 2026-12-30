"""Mastery claims for goals components. No database and no model call."""

from app.goals_shapes import SKILL_KEYS
from app.kc_pipeline import assemble_blueprint, blueprint_bundle, unit_bundle, unit_schema
from app.mastery import ARCHETYPES, assign_mastery_spec, parse_mastery_spec
from tests.test_kc_pipeline import _course, _model_blueprint, _sentences, _slug


def _spec(**overrides: object) -> dict:
    body = {
        "archetype": "causal_systems",
        "claims": [
            {"id": "cause", "statement": "Explain why the system changes."},
            {"id": "use", "statement": "Use the cause on a new case."},
        ],
        "target_level": 0,
        "skills": ["causes", "explaining"],
    }
    body.update(overrides)
    return body


def test_blueprint_assigns_claims_before_any_block_list() -> None:
    for title, summary, expected in (
        ("How AI works", "How a model turns a prompt into a reply.", "causal_systems"),
        ("Psychology", "How memory and attention work in the mind.", "causal_systems"),
        ("Reading comprehension", "Cite evidence from an informational text.", "textual_interpretive"),
        ("Solve a linear equation", "Calculate the unknown.", "procedural_conceptual"),
        ("Define scarcity", "The vocabulary of a limited resource.", "factual_terminological"),
    ):
        spec = assign_mastery_spec(None, title=title, summary=summary)
        assert spec["archetype"] == expected
        assert spec["archetype"] in ARCHETYPES
        assert 2 <= len(spec["claims"]) <= 3
        assert all(isinstance(item["statement"], str) and item["statement"] for item in spec["claims"])
        assert spec["target_level"] in (0, 1, 2, 3)
        assert set(spec["skills"]) <= set(SKILL_KEYS)
        assert "blocks" not in spec

    blueprint = assemble_blueprint(_model_blueprint(5), bounds=(4, 6), taken=set(), make_code=_slug)
    rows = [item for unit in blueprint["units"] for item in unit["components"]]
    assert all("blocks" not in item and "_mastery_raw" not in item for item in rows)
    assert [item["mastery_spec"]["archetype"] for item in rows] == ["causal_systems"] * 5

    supplied = _model_blueprint(5)
    supplied["units"][1]["components"][-1]["mastery_spec"] = _spec(archetype="procedural_conceptual")
    kept = assemble_blueprint(supplied, bounds=(4, 6), taken=set(), make_code=_slug)
    last = [item for unit in kept["units"] for item in unit["components"]][-1]
    assert last["mastery_spec"]["archetype"] == "procedural_conceptual"
    assert last["mastery_spec"]["target_level"] == 0
    assert [item["id"] for item in last["mastery_spec"]["claims"]] == ["cause", "use"]
    assert last["mastery_spec"]["skills"] == ["causes", "explaining"]

    bundle = blueprint_bundle(course=_course(), brief="A brief about triangles.", model="gpt-4.1")
    prompt = bundle["system_prompt"].lower()
    assert "before any block" not in prompt
    assert "recipe" not in prompt
    required = bundle["schema"]["properties"]["units"]["items"]["properties"]["components"]["items"]
    assert required["required"] == ["ref", "title", "summary", "prerequisites"]
    assert "blocks" not in required["properties"]
    assert "mastery_spec" not in required["properties"]

    unit = unit_schema(["idea-4", "idea-5"])
    item = unit["properties"]["components"]["items"]
    assert list(item["properties"]) == ["code", "description"]
    written = unit_bundle(
        course=_course(),
        brief="A brief about triangles.",
        blueprint=blueprint,
        descriptions={row["code"]: _sentences(row["title"]) for row in blueprint["units"][0]["components"]},
        unit_index=1,
        model="gpt-4.1",
    )
    assert "before any block" not in written["system_prompt"].lower()
    assert "mastery_spec" not in written["system_prompt"]


def test_a_model_spec_round_trips_and_a_second_scale_is_dropped() -> None:
    raw = _spec(target_level=0, skills=["inquiry", "evidence"])
    raw["icap"] = 5
    parsed = parse_mastery_spec(raw)
    assert parsed == {
        "archetype": "causal_systems",
        "claims": raw["claims"],
        "target_level": 0,
        "skills": ["inquiry", "evidence"],
    }
    assert assign_mastery_spec(raw, title="How AI works") == parsed
    assert assign_mastery_spec({**raw, "target_level": 5}, title="How AI works")["target_level"] == 2
    try:
        parse_mastery_spec({**raw, "target_level": 5})
    except ValueError as exc:
        assert "target_level" in str(exc)
    else:
        raise AssertionError("target_level 5 was stored")
