"""The parent Courses tab: list, create, and delete a draft. No model is called."""

import json
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.database import SessionLocal
from app.main import app
from app.models import KcGoal, KcNode, Parent, Student
from app.parent_courses import CHILD_STARTED, LIVE_COURSE, NOT_OWNER, NOT_OWNER_OPEN, WAS_PUBLISHED
from app.seed import seed
from app.studio import DELETE_PASSWORD
from tests.blocks_course import make_blocks_course

client = TestClient(app)
GOALS_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "items_classical_conditioning.json"
GOALS_OUTCOMES = [
    {"id": "o1", "text": "Explain how classical conditioning produces a learned response."},
    {"id": "o2", "text": "Tell classical conditioning apart from operant conditioning in a new example."},
    {"id": "o3", "text": "Predict how a conditioned response weakens and returns."},
]


def _parent() -> str:
    created = client.post("/parents", json={"name": f"ZZ Course Parent {uuid.uuid4().hex[:6]}"})
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _drop_parents(*ids: str) -> None:
    db = SessionLocal()
    try:
        db.execute(delete(Parent).where(Parent.id.in_([uuid.UUID(item) for item in ids])))
        db.commit()
    finally:
        db.close()


def _drop_courses(*ids: str) -> None:
    for course_id in ids:
        client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})


def _goal(course_id: str) -> KcGoal | None:
    db = SessionLocal()
    try:
        return db.get(KcGoal, uuid.UUID(course_id))
    finally:
        db.close()


def _student_id() -> str:
    db = SessionLocal()
    try:
        seed(db)
        row = db.scalar(select(Student).where(Student.is_test.is_(False)).order_by(Student.slug))
        assert row is not None
        return str(row.id)
    finally:
        db.close()


def _draft(parent_id: str, title: str | None = None, **extra: object) -> dict:
    created = client.post(
        f"/parents/{parent_id}/courses",
        json={"title": title or f"ZZ parent draft {uuid.uuid4().hex[:6]}", **extra},
    )
    assert created.status_code == 200, created.text
    return created.json()


def _block_draft(parent_id: str, title: str | None = None) -> dict:
    """An existing blocks course owned by this parent. New parent courses use learning goals."""
    created = make_blocks_course(
        title=title or f"ZZ parent block {uuid.uuid4().hex[:6]}",
        description="A saved blocks course.",
        audience="9-11",
        kind="mastery",
    )
    db = SessionLocal()
    try:
        goal = db.get(KcGoal, uuid.UUID(created["id"]))
        assert goal is not None
        goal.created_by_parent_id = uuid.UUID(parent_id)
        goal.catalog_tier = "custom"
        db.commit()
    finally:
        db.close()
    opened = client.get(f"/kc/courses/{created['id']}")
    assert opened.status_code == 200, opened.text
    return opened.json()


def _add_lesson(course_id: str) -> str:
    """One lesson with every field the ready check asks for."""
    code = f"zz-pc-{uuid.uuid4().hex[:8]}"
    pushed = client.post(
        f"/kc/courses/{course_id}/push",
        json={"components": [{"code": code, "title": "Parent lesson"}]},
    )
    assert pushed.status_code == 200, pushed.text
    node_id = pushed.json()["components"][0]["id"]
    course = client.get(f"/kc/courses/{course_id}")
    assert course.status_code == 200, course.text
    if course.json().get("lesson_format") == "items":
        saved_outcomes = client.put(f"/kc/courses/{course_id}/outcomes", json={"outcomes": GOALS_OUTCOMES})
        assert saved_outcomes.status_code == 200, saved_outcomes.text
        spec = json.loads(GOALS_FIXTURE.read_text())
        spec["key_items"] = [
            "Unconditioned stimulus and response",
            "Conditioned stimulus and response",
            "Pairing a signal with the unconditioned stimulus",
        ]
        from tests.test_item_creator import with_depth_lines

        spec = with_depth_lines(spec)
        stored = client.post(
            f"/kc/nodes/{node_id}/lesson",
            json={"result": spec},
        )
        assert stored.status_code == 200, stored.text
        return node_id
    saved = client.put(
        f"/kc/nodes/{node_id}",
        json={
            "title": "Parent lesson",
            "outline": "How the fact works.",
            "core_truth": "The river is blue.",
            "rubric": ["Names the color."],
            "misconceptions": [],
            "prerequisite_codes": [],
            "encompasses_codes": [],
            "blocks": [
                {
                    "id": "blk-1",
                    "type": "topic_goal",
                    "data": {"topic": "Parent lesson", "goal": "Explain the color."},
                }
            ],
        },
    )
    assert saved.status_code == 200, saved.text
    return node_id


def _publish(course_id: str) -> str:
    node_id = _add_lesson(course_id)
    ready = client.post(f"/kc/courses/{course_id}/ready")
    assert ready.status_code == 200, ready.text
    return node_id


def _listed(parent_id: str) -> list[dict]:
    listed = client.get(f"/parents/{parent_id}/courses")
    assert listed.status_code == 200, listed.text
    return listed.json()


def test_upgrade_head_adds_the_two_course_columns() -> None:
    from pathlib import Path

    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from sqlalchemy import inspect

    from app.database import engine

    ini = Path(__file__).resolve().parents[1] / "alembic.ini"
    script = ScriptDirectory.from_config(Config(str(ini)))
    head = script.get_current_head()
    assert head is not None
    assert "052_kc_goals_parent_courses" in {rev.revision for rev in script.iterate_revisions(head, "base")}
    schema = inspect(engine)
    columns = {column["name"]: column for column in schema.get_columns("kc_goals")}
    assert columns["created_by_parent_id"]["nullable"] is True
    assert columns["published_at"]["nullable"] is True
    owner_keys = [
        key for key in schema.get_foreign_keys("kc_goals") if key["constrained_columns"] == ["created_by_parent_id"]
    ]
    assert [key["referred_table"] for key in owner_keys] == ["parents"]
    assert owner_keys[0]["options"].get("ondelete") == "SET NULL"


def test_create_starts_an_empty_draft_owned_by_the_parent() -> None:
    parent_id = _parent()
    other_id = _parent()
    course_id = ""
    try:
        made = _draft(parent_id, "  ZZ   Fractions for Maya  ", audience="6-8", description="Add two fractions.")
        course_id = made["id"]
        assert made["title"] == "ZZ Fractions for Maya"
        assert made["description"] == "Add two fractions."
        assert made["audience"] == "6-8"
        assert made["status"] == "draft"
        assert made["lesson_count"] == 0
        assert made["published_at"] is None
        assert made["can_delete"] is True
        assert made["delete_blocked"] == ""

        goal = _goal(course_id)
        assert goal is not None
        assert str(goal.created_by_parent_id) == parent_id
        assert goal.catalog_tier == "custom"
        assert goal.ready is False
        assert goal.kind == "mastery"

        assert [item["id"] for item in _listed(parent_id)] == [course_id]
        assert _listed(other_id) == []
        # A draft is not on any child's list, and the admin creator still lists it.
        assert course_id not in {item["id"] for item in client.get("/kc/tutor/courses").json()}
        assert course_id in {item["id"] for item in client.get("/kc/courses").json()}
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id, other_id)


def test_create_uses_the_default_ages_and_refuses_bad_input() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        made = _draft(parent_id)
        course_id = made["id"]
        assert made["audience"] == "9-11"

        assert client.post(f"/parents/{parent_id}/courses", json={"title": "   "}).status_code == 422
        assert client.post(f"/parents/{parent_id}/courses", json={"title": ""}).status_code == 422
        assert client.post(f"/parents/{parent_id}/courses", json={}).status_code == 422
        assert client.post(f"/parents/{parent_id}/courses", json={"title": "x" * 241}).status_code == 422
        bad_ages = client.post(f"/parents/{parent_id}/courses", json={"title": "ZZ ages", "audience": "3-5"})
        assert bad_ages.status_code == 422
        assert bad_ages.json()["detail"] == "Ages are 6-8, 9-11, 12-14, or 15-17."
        assert [item["id"] for item in _listed(parent_id)] == [course_id]

        missing = str(uuid.uuid4())
        assert client.post(f"/parents/{missing}/courses", json={"title": "ZZ nobody"}).status_code == 404
        assert client.get(f"/parents/{missing}/courses").status_code == 404
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def test_two_drafts_may_share_a_title() -> None:
    parent_id = _parent()
    ids: list[str] = []
    try:
        title = f"ZZ same title {uuid.uuid4().hex[:6]}"
        ids = [_draft(parent_id, title)["id"], _draft(parent_id, title)["id"]]
        assert ids[0] != ids[1]
        codes = {_goal(course_id).code for course_id in ids}  # type: ignore[union-attr]
        assert len(codes) == 2
    finally:
        _drop_courses(*ids)
        _drop_parents(parent_id)


def test_list_puts_drafts_first_then_published_by_title() -> None:
    parent_id = _parent()
    ids: list[str] = []
    try:
        tag = uuid.uuid4().hex[:6]
        older = _draft(parent_id, f"ZZ older draft {tag}")
        newer = _draft(parent_id, f"ZZ newer draft {tag}")
        zebra = _draft(parent_id, f"ZZ zebra {tag}")
        apple = _draft(parent_id, f"ZZ apple {tag}")
        ids = [older["id"], newer["id"], zebra["id"], apple["id"]]
        _publish(zebra["id"])
        _publish(apple["id"])
        # A lesson added to the older draft is a newer save, so it moves to the top.
        _add_lesson(older["id"])

        rows = _listed(parent_id)
        assert [item["id"] for item in rows] == [older["id"], newer["id"], apple["id"], zebra["id"]]
        assert [item["status"] for item in rows] == ["draft", "draft", "published", "published"]
        assert rows[0]["lesson_count"] == 1
        assert rows[1]["lesson_count"] == 0
        assert rows[2]["published_at"] is not None
        assert rows[2]["can_delete"] is False
        assert rows[2]["delete_blocked"] == WAS_PUBLISHED
        assert rows[0]["can_delete"] is True
    finally:
        _drop_courses(*ids)
        _drop_parents(parent_id)


def test_delete_removes_the_draft_and_its_own_lessons() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id)["id"]
        node_id = _add_lesson(course_id)

        gone = client.delete(f"/parents/{parent_id}/courses/{course_id}")
        assert gone.status_code == 200, gone.text
        assert gone.json() == {"deleted": True}
        assert _listed(parent_id) == []
        assert client.get(f"/kc/courses/{course_id}").status_code == 404
        db = SessionLocal()
        try:
            assert db.get(KcNode, uuid.UUID(node_id)) is None
        finally:
            db.close()
        assert client.delete(f"/parents/{parent_id}/courses/{course_id}").status_code == 404
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def test_delete_is_refused_for_a_course_the_parent_did_not_make() -> None:
    parent_id = _parent()
    other_id = _parent()
    ids: list[str] = []
    try:
        theirs = _draft(other_id)["id"]
        admin_made = make_blocks_course(title=f"ZZ admin course {uuid.uuid4().hex[:6]}", audience="9-11", kind="mastery")
        assert admin_made.status_code == 200, admin_made.text
        ids = [theirs, admin_made.json()["id"]]

        for course_id in ids:
            refused = client.delete(f"/parents/{parent_id}/courses/{course_id}")
            assert refused.status_code == 403, refused.text
            assert refused.json()["detail"] == NOT_OWNER
            assert _goal(course_id) is not None
        assert client.delete(f"/parents/{uuid.uuid4()}/courses/{theirs}").status_code == 404
    finally:
        _drop_courses(*ids)
        _drop_parents(parent_id, other_id)


def test_delete_is_refused_once_the_course_was_published() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id)["id"]
        node_id = _publish(course_id)
        first = _goal(course_id)
        assert first is not None and first.ready is True and first.published_at is not None

        live = client.delete(f"/parents/{parent_id}/courses/{course_id}")
        assert live.status_code == 409, live.text
        assert live.json()["detail"] == WAS_PUBLISHED

        # An edit takes the course off the child list. It still counts as published.
        edited = client.put(
            f"/kc/nodes/{node_id}",
            json={
                "title": "Parent lesson, edited",
                "outline": "How the fact works.",
                "core_truth": "The river is blue.",
                "rubric": ["Names the color."],
                "misconceptions": [],
                "prerequisite_codes": [],
                "encompasses_codes": [],
                "blocks": [
                    {"id": "blk-1", "type": "topic_goal", "data": {"topic": "Parent lesson", "goal": "Explain it."}}
                ],
            },
        )
        assert edited.status_code == 200, edited.text
        hidden = _goal(course_id)
        assert hidden is not None and hidden.ready is False
        assert hidden.published_at == first.published_at
        row = _listed(parent_id)[0]
        assert row["status"] == "draft"
        assert row["published_at"] is not None
        assert row["can_delete"] is False

        after_edit = client.delete(f"/parents/{parent_id}/courses/{course_id}")
        assert after_edit.status_code == 409, after_edit.text
        assert after_edit.json()["detail"] == WAS_PUBLISHED

        # Publishing again keeps the first date.
        assert client.post(f"/kc/courses/{course_id}/ready").status_code == 200
        again = _goal(course_id)
        assert again is not None and again.published_at == first.published_at
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def test_delete_is_refused_once_a_child_has_started() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id)["id"]
        node_id = _publish(course_id)
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": _student_id(), "course_id": course_id, "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        # Clear the publish marks, so the started rule is the only one left to refuse.
        db = SessionLocal()
        try:
            goal = db.get(KcGoal, uuid.UUID(course_id))
            assert goal is not None
            goal.ready = False
            goal.published_at = None
            db.commit()
        finally:
            db.close()

        row = _listed(parent_id)[0]
        assert row["can_delete"] is False
        assert row["delete_blocked"] == CHILD_STARTED
        refused = client.delete(f"/parents/{parent_id}/courses/{course_id}")
        assert refused.status_code == 409, refused.text
        assert refused.json()["detail"] == CHILD_STARTED
        assert _goal(course_id) is not None
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def test_removing_a_parent_keeps_the_course_without_an_owner() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id)["id"]
        _drop_parents(parent_id)
        goal = _goal(course_id)
        assert goal is not None
        assert goal.created_by_parent_id is None
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def _shell(course_id: str, **extra: object) -> dict:
    body: dict = {
        "title": "ZZ shell course",
        "description": "Add two fractions.",
        "audience": "9-11",
        "kind": "mastery",
        "minutes": None,
        "step": "describe",
        "model": "gpt-4.1",
        "intake": {
            "reading_level": "age",
            "depth": "standard",
            "source_text": "",
            "align_syllabus": False,
        },
        "allowed_block_types": ["explanation", "mcq", "topic_goal"],
    }
    body.update(extra)
    return body


def test_a_new_draft_opens_on_describe() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id)["id"]
        opened = client.get(f"/parents/{parent_id}/courses/{course_id}")
        assert opened.status_code == 200, opened.text
        body = opened.json()
        assert body["step"] == "describe"
        assert body["model"] == "gpt-6-luna"
        assert body["lesson_format"] == "items"
        assert body["editable"] is True
        assert body["lesson_count"] == 0
        assert body["intake"]["depth"] == "standard"
        assert body["status"] == "draft"
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def test_saving_the_shell_keeps_the_step_and_writes_no_lessons() -> None:
    parent_id = _parent()
    other_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id, "ZZ shell course")["id"]
        saved = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(
                course_id,
                step="shape",
                model="gpt-4o-mini",
                description="Compare fractions.",
                intake={
                    "reading_level": "easier",
                    "depth": "intro",
                    "source_text": "Unit 1: Meaning\n- Parts of a whole\n- A fraction on a line",
                    "align_syllabus": False,
                    "starting_point": "Halves with pictures",
                },
            ),
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["step"] == "shape"
        assert saved.json()["model"] == "gpt-4o-mini"
        assert saved.json()["intake"]["depth"] == "intro"
        assert saved.json()["intake"]["reading_level"] == "easier"
        assert saved.json()["lesson_count"] == 0
        assert "Parts of a whole" in saved.json()["intake"]["source_text"]

        again = client.get(f"/parents/{parent_id}/courses/{course_id}")
        assert again.json()["step"] == "shape"
        assert again.json()["description"] == "Compare fractions."
        assert client.get(f"/parents/{other_id}/courses/{course_id}").status_code == 403
        assert client.get(f"/parents/{other_id}/courses/{course_id}").json()["detail"] == NOT_OWNER_OPEN
        missing = client.get(f"/parents/{parent_id}/courses/{uuid.uuid4()}")
        assert missing.status_code == 404
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id, other_id)


def test_a_live_course_cannot_be_changed_from_the_builder() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id, "ZZ live shell")["id"]
        _publish(course_id)
        refused = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(course_id, title="ZZ renamed", step="shape"),
        )
        assert refused.status_code == 409, refused.text
        assert refused.json()["detail"] == LIVE_COURSE
        opened = client.get(f"/parents/{parent_id}/courses/{course_id}")
        assert opened.json()["editable"] is False
        assert opened.json()["title"] == "ZZ live shell"
        assert opened.json()["status"] == "published"
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def test_a_bad_step_or_model_is_refused() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id)["id"]
        bad_step = client.patch(f"/parents/{parent_id}/courses/{course_id}", json=_shell(course_id, step="publish"))
        assert bad_step.status_code == 422
        bad_model = client.patch(f"/parents/{parent_id}/courses/{course_id}", json=_shell(course_id, model="gpt-9"))
        assert bad_model.status_code == 422
        assert client.get(f"/parents/{parent_id}/courses/{course_id}").json()["step"] == "describe"
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


BRIEF = (
    "This course follows the water cycle for ages nine to eleven. "
    "The child explains evaporation, clouds, rain, and rivers. "
    "Examples stay with the rivers the parent named. "
    "The last lesson asks the child to tell the whole path."
)


def test_similar_titles_match_ready_courses_only() -> None:
    parent_id = _parent()
    ids: list[str] = []
    try:
        draft_id = _draft(parent_id, "ZZ tide pools")["id"]
        ids.append(draft_id)
        same_id = _draft(parent_id, "zz Tide-Pools!")["id"]
        ids.append(same_id)
        _publish(same_id)
        longer_id = _draft(parent_id, "ZZ tide pools and stars")["id"]
        ids.append(longer_id)
        _publish(longer_id)
        short_id = _draft(parent_id, "ZZ tide")["id"]
        ids.append(short_id)
        _publish(short_id)
        math_id = _draft(parent_id, "ZZ mathematics")["id"]
        ids.append(math_id)
        _publish(math_id)
        hidden_id = _draft(parent_id, "ZZ tide pools")["id"]
        ids.append(hidden_id)
        opened = client.get(f"/parents/{parent_id}/courses/{draft_id}")
        assert opened.status_code == 200, opened.text
        similar = opened.json()["similar"]
        titles = [item["title"] for item in similar]
        found = {item["id"] for item in similar}
        assert same_id in found
        assert longer_id in found
        assert short_id not in found
        assert math_id not in found
        assert hidden_id not in found
        assert draft_id not in found
        assert "ZZ tide" not in titles
        own = client.get(f"/parents/{parent_id}/courses/{same_id}")
        assert same_id not in {item["id"] for item in own.json()["similar"]}
        math = _draft(parent_id, "ZZ math")["id"]
        ids.append(math)
        listed = client.get(f"/parents/{parent_id}/courses/{math}")
        assert math_id not in {item["id"] for item in listed.json()["similar"]}
    finally:
        _drop_courses(*ids)
        _drop_parents(parent_id)


def test_a_read_stores_the_card_and_a_later_save_keeps_the_brief() -> None:
    parent_id = _parent()
    other_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id, "ZZ rivers")["id"]
        shaped = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(course_id, title="ZZ rivers", step="shape", model="gpt-4o-mini"),
        )
        assert shaped.status_code == 200, shaped.text
        seeded = client.post(
            f"/kc/courses/{course_id}/pipeline/brief",
            json={"result": {"brief": BRIEF, "questions": ["One?", "Two?", "Three?"]}},
        )
        assert seeded.status_code == 200, seeded.text
        prompt = client.post(
            f"/parents/{parent_id}/courses/{course_id}/describe/prompt",
            json={"message": "My child likes rivers and wants to learn the water cycle.", "model": "gpt-4.1"},
        )
        assert prompt.status_code == 200, prompt.text
        assert "Do not invent" in prompt.json()["system_prompt"]
        assert prompt.json()["output_schema"]["required"] == ["title", "goal", "interests"]
        reading = client.get(f"/parents/{parent_id}/courses/{course_id}")
        assert reading.json()["describe_phase"] == "reading"
        assert reading.json()["brief"] == ""
        assert reading.json()["step"] == "shape"
        assert reading.json()["questions"] == []
        empty = client.post(
            f"/parents/{parent_id}/courses/{course_id}/describe",
            json={"result": {"title": "", "goal": "", "interests": ""}, "audience": "9-11"},
        )
        assert empty.status_code == 422
        stored = client.post(
            f"/parents/{parent_id}/courses/{course_id}/describe",
            json={
                "result": {
                    "title": "The water cycle",
                    "goal": "The child can explain how water moves from clouds to rivers and back.",
                    "interests": "rivers",
                },
                "audience": "9-11",
            },
        )
        assert stored.status_code == 200, stored.text
        body = stored.json()
        assert body["title"] == "The water cycle"
        assert body["describe_understood"] is True
        assert body["describe_phase"] == "briefing"
        assert body["intake"]["interests"] == "rivers"
        assert body["lesson_count"] == 0
        assert body["brief"] == ""
        assert body["step"] == "shape"
        refused = client.post(
            f"/parents/{other_id}/courses/{course_id}/describe/prompt",
            json={"message": "Another parent", "model": "gpt-4.1"},
        )
        assert refused.status_code == 403
        assert refused.json()["detail"] == NOT_OWNER_OPEN
        briefed = client.post(
            f"/kc/courses/{course_id}/pipeline/brief",
            json={"result": {"brief": BRIEF, "questions": ["Which river?", "Pictures?", "A third?"]}},
        )
        assert briefed.status_code == 200, briefed.text
        opened = client.get(f"/parents/{parent_id}/courses/{course_id}")
        assert opened.json()["questions"] == ["Which river?", "Pictures?"]
        assert opened.json()["step"] == "shape"
        assert opened.json()["describe_understood"] is True
        assert opened.json()["lesson_count"] == 0
        edited = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(
                course_id,
                title="The water cycle revised",
                description="The child can explain how water moves, with one more example.",
                step="shape",
                model="gpt-4o-mini",
            ),
        )
        assert edited.status_code == 200, edited.text
        assert edited.json()["brief"].startswith("This course follows the water cycle")
        assert edited.json()["questions"] == ["Which river?", "Pictures?"]
        assert edited.json()["step"] == "shape"
        failed = client.post(
            f"/parents/{parent_id}/courses/{course_id}/describe/failure",
            json={"error": "Add OPENAI_API_KEY to .env.local and restart.", "understood": False},
        )
        assert failed.status_code == 200, failed.text
        assert ".env" not in failed.json()["describe_error"]
        assert "OPENAI_API_KEY" not in failed.json()["describe_error"]
        assert "person who runs this site" in failed.json()["describe_error"]
        assert failed.json()["describe_phase"] == "form"
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id, other_id)


def test_an_outline_chat_change_does_not_approve_or_create_lessons() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id, "ZZ outline")["id"]
        shaped = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(
                course_id,
                title="ZZ outline",
                description="By the end the child can name two angle facts.",
                step="outline",
                model="gpt-4.1",
                intake={
                    "reading_level": "age",
                    "depth": "intro",
                    "component_count": 2,
                    "source_text": "",
                    "align_syllabus": False,
                },
            ),
        )
        assert shaped.status_code == 200, shaped.text
        too_many = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(course_id, step="outline", intake={"reading_level": "age", "depth": "intro", "component_count": 26}),
        )
        assert too_many.status_code == 422
        assert "25 lessons" in too_many.json()["detail"]
        brief = client.post(
            f"/kc/courses/{course_id}/pipeline/brief",
            json={"result": {"brief": BRIEF, "questions": []}},
        )
        assert brief.status_code == 200, brief.text
        planned = client.post(
            f"/kc/courses/{course_id}/pipeline/blueprint",
            json={
                "result": {
                    "outcomes": ["Name the angle sum.", "Explain why a triangle's angles add to a straight line."],
                    "units": [
                        {
                            "title": "Angles",
                            "summary": "Angle facts.",
                            "components": [
                                {"ref": "c1", "title": "Idea 1", "summary": "Teaches idea 1.", "prerequisites": []},
                                {"ref": "c2", "title": "Idea 2", "summary": "Teaches idea 2.", "prerequisites": ["c1"]},
                            ],
                        }
                    ],
                }
            },
        )
        assert planned.status_code == 200, planned.text
        assert planned.json()["approved"] is False
        blueprint = planned.json()["blueprint"]
        first = blueprint["units"][0]["components"][0]
        codes = [item["code"] for item in blueprint["units"][0]["components"]]
        proposal = {
            "reply": "Renamed the first lesson.",
            "changed_codes": [first["code"]],
            "units": [
                {
                    "title": "Angles",
                    "summary": "Angle facts.",
                    "components": [
                        {
                            "code": item["code"],
                            "title": "Renamed lesson" if item["code"] == first["code"] else item["title"],
                            "summary": item["summary"],
                            "prerequisites": item["prerequisites"],
                            "standards": item.get("standards") or [],
                        }
                        for item in blueprint["units"][0]["components"]
                    ],
                }
            ],
        }
        preview = client.post(f"/kc/courses/{course_id}/chat/preview", json={"proposal": proposal})
        assert preview.status_code == 200, preview.text
        assert client.get(f"/parents/{parent_id}/courses/{course_id}").json()["lesson_count"] == 0
        applied = client.post(f"/kc/courses/{course_id}/chat/apply", json={"proposal": proposal, "outline_only": True})
        assert applied.status_code == 200, applied.text
        pipeline = applied.json()["pipeline"]
        assert pipeline["approved"] is False
        assert pipeline["blueprint"]["units"][0]["components"][0]["title"] == "Renamed lesson"
        opened = client.get(f"/parents/{parent_id}/courses/{course_id}")
        assert opened.json()["lesson_count"] == 0
        assert opened.json()["step"] == "outline"
        goal = _goal(course_id)
        assert goal is not None
        assert goal.target_kc_ids in (None, [])
        db = SessionLocal()
        try:
            found = db.scalars(select(KcNode).where(KcNode.code.in_(codes))).all()
            assert found == []
        finally:
            db.close()
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def test_a_kept_unit_survives_and_a_finished_plan_clears_it() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id, "ZZ kept unit")["id"]
        shaped = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(
                course_id,
                title="ZZ kept unit",
                description="By the end the child can name two angle facts.",
                step="outline",
                model="gpt-4.1",
                intake={
                    "reading_level": "age",
                    "depth": "intro",
                    "component_count": 2,
                    "source_text": "",
                    "align_syllabus": False,
                },
            ),
        )
        assert shaped.status_code == 200, shaped.text
        brief = client.post(
            f"/kc/courses/{course_id}/pipeline/brief",
            json={"result": {"brief": BRIEF, "questions": []}},
        )
        assert brief.status_code == 200, brief.text
        early = client.post(
            f"/kc/courses/{course_id}/pipeline/blueprint/part",
            json={"index": 1, "result": {"unit": {"title": "Too soon"}}},
        )
        assert early.status_code == 409
        kept = client.post(
            f"/kc/courses/{course_id}/pipeline/blueprint/part",
            json={"index": 0, "result": {"unit": {"title": "Angles"}, "outcomes": ["Name the angle sum.", "Use it."]}},
        )
        assert kept.status_code == 200, kept.text
        assert kept.json()["kept"] == 1
        prompt = client.post(
            f"/kc/courses/{course_id}/pipeline/blueprint/prompt",
            json={"model": "gpt-4.1"},
        )
        assert prompt.status_code == 200, prompt.text
        assert prompt.json()["landed"][0]["unit"]["title"] == "Angles"
        assert client.get(f"/parents/{parent_id}/courses/{course_id}").json()["step"] == "outline"
        stored = client.post(
            f"/kc/courses/{course_id}/pipeline/blueprint",
            json={
                "result": {
                    "outcomes": ["Name the angle sum.", "Explain why a triangle's angles add to a straight line."],
                    "units": [
                        {
                            "title": "Angles",
                            "summary": "Angle facts.",
                            "components": [
                                {"ref": "c1", "title": "Idea 1", "summary": "Teaches idea 1.", "prerequisites": []},
                                {"ref": "c2", "title": "Idea 2", "summary": "Teaches idea 2.", "prerequisites": ["c1"]},
                            ],
                        }
                    ],
                }
            },
        )
        assert stored.status_code == 200, stored.text
        again = client.post(
            f"/kc/courses/{course_id}/pipeline/blueprint/prompt",
            json={"model": "gpt-4.1"},
        )
        assert again.status_code == 200, again.text
        assert "landed" not in again.json()
        assert client.get(f"/parents/{parent_id}/courses/{course_id}").json()["lesson_count"] == 0
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def _lesson_draft(**blocks: object) -> dict:
    body: dict = {
        "title": "The river",
        "description": "The river in this course is blue.",
        "outline": "How the river looks.",
        "core_truth": "The river in this course is blue.",
        "misconceptions": [],
        "blocks": [],
    }
    body.update(blocks)
    return body


def test_one_lesson_stores_and_a_placeholder_fails_the_final_check() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _block_draft(parent_id, "ZZ lesson activities")["id"]
        shaped = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(course_id, title="ZZ lesson activities", step="build"),
        )
        assert shaped.status_code == 200, shaped.text
        pushed = client.post(
            f"/kc/courses/{course_id}/push",
            json={"components": [{"code": "zz-river", "title": "The river"}]},
        )
        assert pushed.status_code == 200, pushed.text
        node_id = pushed.json()["components"][0]["id"]
        clean = client.post(
            f"/kc/nodes/{node_id}/lesson",
            json={
                "result": _lesson_draft(
                    blocks=[
                        {
                            "id": "blk_color",
                            "type": "topic_goal",
                            "data": {"topic": "color", "goal": "Recall the color"},
                        }
                    ]
                )
            },
        )
        assert clean.status_code == 200, clean.text
        assert clean.json()["written"] is True
        assert "blocks" not in clean.json()
        ready = client.get(f"/kc/courses/{course_id}/build")
        assert ready.status_code == 200, ready.text
        assert ready.json()["final_check"] is True
        assert ready.json()["lessons_done"] == 1
        assert "A brass key" not in ready.text

        placeholder = client.post(
            f"/kc/nodes/{node_id}/lesson",
            json={
                "result": _lesson_draft(
                    blocks=[
                        {
                            "id": "blk_q",
                            "type": "mcq",
                            "data": {
                                "mode": "static",
                                "question_stem": "Which sentence is true?",
                                "choices": [
                                    {"id": "a", "text": "The claim holds.", "is_correct": True},
                                    {"id": "b", "text": "A near miss.", "is_correct": False},
                                ],
                                "correct_explanation": "The river is blue.",
                            },
                        }
                    ]
                )
            },
        )
        assert placeholder.status_code == 200, placeholder.text
        assert placeholder.json()["placeholder"] is True
        assert placeholder.json()["written"] is False
        held = client.get(f"/kc/courses/{course_id}/build")
        assert held.json()["final_check"] is False
        assert held.json()["lessons_done"] == 0
        assert held.json()["failed"][0]["reasons"] == ["This lesson still has placeholder text."]
        assert "The claim holds." not in held.text

        stock = client.post(
            f"/kc/nodes/{node_id}/lesson",
            json={
                "result": _lesson_draft(
                    blocks=[
                        {
                            "id": "blk_read",
                            "type": "explanation",
                            "data": {
                                "block_title": "The river",
                                "topics": [
                                    {
                                        "id": "t1",
                                        "title": "The scene",
                                        "explanation": "A brass key sits on the table in the first scene.",
                                    }
                                ],
                                "summary_takeaway": "The river is blue.",
                            },
                        }
                    ]
                )
            },
        )
        assert stock.status_code == 200, stock.text
        assert stock.json()["stock_passage"] is True
        assert stock.json()["placeholder"] is False
        checked = client.get(f"/kc/courses/{course_id}/build")
        assert checked.json()["final_check"] is False
        assert checked.json()["failed"][0]["reasons"] == ["This lesson still has the stock passage."]
        assert "A brass key" not in checked.text
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def test_the_admin_delete_still_needs_the_password() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _draft(parent_id)["id"]
        wrong = client.post(f"/kc/courses/{course_id}/delete", json={"password": "not-it"})
        assert wrong.status_code == 422
        assert _goal(course_id) is not None
        right = client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
        assert right.status_code == 200, right.text
        assert _goal(course_id) is None
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def test_a_hand_added_activity_is_tagged_and_capped_at_eight() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _block_draft(parent_id, "ZZ review edits")["id"]
        shaped = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(course_id, title="ZZ review edits", step="review"),
        )
        assert shaped.status_code == 200, shaped.text
        pushed = client.post(
            f"/kc/courses/{course_id}/push",
            json={
                "components": [
                    {
                        "code": "zz-river",
                        "title": "The river",
                        "mastery_spec": {
                            "archetype": "factual_terminological",
                            "claims": [
                                {"id": "c1", "statement": "Name the color of the river."},
                                {"id": "c2", "statement": "Use the color on a new example."},
                            ],
                            "target_level": 1,
                            "skills": ["explaining"],
                        },
                    }
                ]
            },
        )
        assert pushed.status_code == 200, pushed.text
        node_id = pushed.json()["components"][0]["id"]
        added = client.put(
            f"/kc/nodes/{node_id}/activities",
            json={
                "blocks": [
                    {
                        "id": "blk_hand",
                        "type": "explanation",
                        "data": {
                            "block_title": "The color",
                            "topics": [{"id": "t1", "title": "Color", "explanation": "The river is blue."}],
                        },
                    }
                ]
            },
        )
        assert added.status_code == 200, added.text
        assert added.json()["count"] == 1
        assert added.json()["blocks"][0]["claim_ids"] == ["c1"]
        opened = client.get(f"/kc/nodes/{node_id}")
        assert opened.status_code == 200, opened.text
        assert opened.json()["blocks"][0]["claim_ids"] == ["c1"]
        assert opened.json()["blocks"][0]["data"]["topics"][0]["explanation"] == "The river is blue."

        too_many = client.put(
            f"/kc/nodes/{node_id}/activities",
            json={
                "blocks": [
                    {"id": f"blk_{index}", "type": "explanation", "data": {"block_title": f"Part {index}"}}
                    for index in range(9)
                ]
            },
        )
        assert too_many.status_code == 422
        assert "eight" in too_many.json()["detail"]
        kept = client.get(f"/kc/nodes/{node_id}")
        assert len(kept.json()["blocks"]) == 1
        assert kept.json()["blocks"][0]["id"] == "blk_hand"

        switched = client.post(f"/kc/nodes/{node_id}/lesson-type", json={"archetype": "causal_systems"})
        assert switched.status_code == 200, switched.text
        assert switched.json()["archetype"] == "causal_systems"
        assert switched.json()["claims"][0]["id"] == "c1"
        after = client.get(f"/kc/nodes/{node_id}")
        assert after.json()["mastery_spec"]["archetype"] == "causal_systems"
        assert after.json()["blocks"][0]["claim_ids"] == ["c1"]
        assert after.json()["blocks"][0]["id"] == "blk_hand"
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def _spec() -> dict:
    return {
        "claims": [
            {"id": "c1", "statement": "Name the color of the river."},
            {"id": "c2", "statement": "Use the color on a new example."},
        ],
        "target_level": 1,
        "skills": ["explaining"],
    }


def _explanation(block_id: str, words: str) -> dict:
    return {
        "id": block_id,
        "type": "explanation",
        "data": {"block_title": "The color", "topics": [{"id": "t1", "title": "Color", "explanation": words}]},
    }


def _question(block_id: str, stem: str) -> dict:
    return {
        "id": block_id,
        "type": "mcq",
        "data": {
            "mode": "static",
            "question_stem": stem,
            "choices": [
                {"id": "a", "text": "Blue.", "is_correct": True},
                {"id": "b", "text": "Red.", "is_correct": False},
            ],
            "correct_explanation": "The river is blue.",
        },
    }


def test_a_refine_keeps_two_questions_and_undo_restores_the_lesson() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _block_draft(parent_id, "ZZ refine")["id"]
        shaped = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(
                course_id,
                title="ZZ refine",
                step="review",
                allowed_block_types=["explanation", "mcq", "topic_goal"],
            ),
        )
        assert shaped.status_code == 200, shaped.text
        pushed = client.post(
            f"/kc/courses/{course_id}/push",
            json={
                "components": [
                    {"code": "zz-river", "title": "The river", "mastery_spec": {**_spec(), "archetype": "factual_terminological"}},
                    {"code": "zz-sea", "title": "The sea", "mastery_spec": {**_spec(), "archetype": "factual_terminological"}},
                ]
            },
        )
        assert pushed.status_code == 200, pushed.text
        by_title = {item["title"]: item["id"] for item in pushed.json()["components"]}
        river = by_title["The river"]
        sea = by_title["The sea"]
        for node_id, words in ((river, "The river is blue."), (sea, "The sea is wide.")):
            saved = client.put(
                f"/kc/nodes/{node_id}/activities",
                json={"blocks": [_explanation("blk_color", words)]},
            )
            assert saved.status_code == 200, saved.text

        proposal = {
            "summary": "Add two questions at the end.",
            "blocks": [
                _explanation("blk_color", "The river is blue."),
                _question("blk_q1", "Which color is the river?"),
                _question("blk_q2", "Where does the color show?"),
            ],
        }
        preview = client.post(
            f"/kc/courses/{course_id}/refine/preview",
            json={"scope": "lesson", "node_id": river, "message": "Add two questions.", "proposal": proposal},
        )
        assert preview.status_code == 200, preview.text
        assert [block["type"] for block in preview.json()["lessons"][0]["blocks"]] == ["explanation", "mcq", "mcq"]
        asked = client.post(
            f"/kc/courses/{course_id}/refine/prompt",
            json={"scope": "lesson", "node_id": river, "message": "Add two multiple choice questions.", "model": "gpt-4.1"},
        )
        assert asked.status_code == 200, asked.text
        lesson_prompt = asked.json()["system_prompt"]
        assert "1 to 8" in lesson_prompt
        assert "second activity of the same type" in lesson_prompt
        assert "1 to 6" not in lesson_prompt
        every = client.post(
            f"/kc/courses/{course_id}/refine/prompt",
            json={"scope": "course", "node_id": river, "message": "Add two multiple choice questions.", "model": "gpt-4.1"},
        )
        assert every.status_code == 200, every.text
        block_schema = every.json()["schema"]["properties"]["lessons"]["items"]["properties"]["blocks"]
        assert block_schema["type"] == "array"
        assert "items" in block_schema
        assert client.get(f"/kc/nodes/{river}").json()["blocks"][0]["id"] == "blk_color"
        assert len(client.get(f"/kc/nodes/{river}").json()["blocks"]) == 1
        assert len(client.get(f"/kc/nodes/{sea}").json()["blocks"]) == 1

        applied = client.post(f"/kc/nodes/{river}/refine", json={"blocks": proposal["blocks"]})
        assert applied.status_code == 200, applied.text
        assert applied.json()["count"] == 3
        stored = client.get(f"/kc/nodes/{river}").json()["blocks"]
        assert [block["type"] for block in stored] == ["explanation", "mcq", "mcq"]
        assert [block["data"]["question_stem"] for block in stored if block["type"] == "mcq"] == [
            "Which color is the river?",
            "Where does the color show?",
        ]
        assert stored[1]["claim_ids"] == ["c1"]
        assert stored[2]["claim_ids"] == ["c1"]
        untouched = client.get(f"/kc/nodes/{sea}").json()["blocks"]
        assert len(untouched) == 1
        assert untouched[0]["data"]["topics"][0]["explanation"] == "The sea is wide."

        undone = client.post(f"/kc/nodes/{river}/refine/undo")
        assert undone.status_code == 200, undone.text
        restored = client.get(f"/kc/nodes/{river}").json()["blocks"]
        assert len(restored) == 1
        assert restored[0]["id"] == "blk_color"
        assert restored[0]["data"]["topics"][0]["explanation"] == "The river is blue."
        assert client.get(f"/kc/courses/{course_id}/refine").json()["undo"] == []
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def _topic_block(goal: str) -> dict:
    return {"id": "blk-1", "type": "topic_goal", "data": {"topic": "Parent lesson", "goal": goal}}


def test_publish_sets_the_owner_the_date_and_the_tier_and_an_edit_stays_ready() -> None:
    created = client.post("/parents", json={"name": "ZZ Sam"})
    assert created.status_code == 200, created.text
    parent_id = created.json()["id"]
    course_id = ""
    other_id = ""
    try:
        course_id = _block_draft(parent_id, "ZZ Fractions guide for home")["id"]
        other_id = _block_draft(parent_id, "ZZ Fractions guide")["id"]
        _publish(other_id)
        db = SessionLocal()
        try:
            goal = db.get(KcGoal, uuid.UUID(course_id))
            assert goal is not None
            goal.catalog_tier = "core"
            db.commit()
        finally:
            db.close()
        node_id = _add_lesson(course_id)

        checked = client.get(
            f"/parents/{parent_id}/courses/{course_id}/title-check",
            params={"title": "ZZ Fractions guide for home"},
        )
        assert checked.status_code == 200, checked.text
        assert other_id in {item["id"] for item in checked.json()["similar"]}

        published = client.post(
            f"/parents/{parent_id}/courses/{course_id}/publish",
            json={"title": "ZZ Fractions guide for home", "description": "Add two fractions.", "show_maker": True},
        )
        assert published.status_code == 200, published.text
        body = published.json()
        assert body["status"] == "published"
        assert body["maker_name"] == "ZZ Sam"
        assert body["show_maker"] is True
        assert other_id in {item["id"] for item in body["similar"]}
        live = _goal(course_id)
        assert live is not None
        assert str(live.created_by_parent_id) == parent_id
        assert live.catalog_tier == "custom"
        assert live.ready is True
        assert live.published_at is not None
        first_date = live.published_at

        edited = client.put(
            f"/kc/nodes/{node_id}/activities",
            json={"blocks": [_topic_block("Explain the color.")]},
        )
        assert edited.status_code == 200, edited.text
        assert edited.json()["ready"] is True
        after_edit = _goal(course_id)
        assert after_edit is not None and after_edit.ready is True
        assert after_edit.published_at == first_date

        hidden = client.put(
            f"/kc/nodes/{node_id}/activities",
            json={"blocks": [_topic_block("The claim holds. Explain the color.")]},
        )
        assert hidden.status_code == 200, hidden.text
        assert hidden.json()["ready"] is False
        refused = client.post(
            f"/parents/{parent_id}/courses/{course_id}/publish",
            json={"title": "ZZ Fractions guide for home", "description": "Add two fractions.", "show_maker": True},
        )
        assert refused.status_code == 422, refused.text
        assert any("placeholder text" in item for item in refused.json()["detail"])
        assert _goal(course_id).ready is False  # type: ignore[union-attr]

        restored = client.put(
            f"/kc/nodes/{node_id}/activities",
            json={"blocks": [_topic_block("Explain the color.")]},
        )
        assert restored.status_code == 200, restored.text
        assert restored.json()["ready"] is True
        again = client.post(
            f"/parents/{parent_id}/courses/{course_id}/publish",
            json={"title": "ZZ Fractions guide for home", "description": "Add two fractions with different denominators.", "show_maker": False},
        )
        assert again.status_code == 200, again.text
        republished = _goal(course_id)
        assert republished is not None and republished.ready is True
        assert republished.published_at == first_date
        assert republished.catalog_tier == "custom"
        assert str(republished.created_by_parent_id) == parent_id
        assert republished.description == "Add two fractions with different denominators."

        cards = client.get("/kc/tutor/courses").json()
        card = next(item for item in cards if item["id"] == course_id)
        assert card["made_by"] == ""
        assert card["is_new"] is True
        shown = client.post(
            f"/parents/{parent_id}/courses/{course_id}/publish",
            json={"title": "ZZ Fractions guide for home", "description": "Add two fractions.", "show_maker": True},
        )
        assert shown.status_code == 200, shown.text
        cards = client.get("/kc/tutor/courses").json()
        card = next(item for item in cards if item["id"] == course_id)
        assert card["made_by"] == "ZZ Sam"
        assert card["is_new"] is True
        assert _goal(course_id).published_at == first_date  # type: ignore[union-attr]
    finally:
        _drop_courses(course_id, other_id)
        _drop_parents(parent_id)


def test_stopped_build_resumes_without_rewriting_a_finished_lesson() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        course_id = _block_draft(parent_id, "ZZ server build")["id"]
        shaped = client.patch(
            f"/parents/{parent_id}/courses/{course_id}",
            json=_shell(course_id, title="ZZ server build", step="build"),
        )
        assert shaped.status_code == 200, shaped.text
        pushed = client.post(
            f"/kc/courses/{course_id}/push",
            json={
                "components": [
                    {"code": "zz-river", "title": "The river"},
                    {"code": "zz-sea", "title": "The sea"},
                ]
            },
        )
        assert pushed.status_code == 200, pushed.text
        river = pushed.json()["components"][0]["id"]
        sea = pushed.json()["components"][1]["id"]
        started = client.post(f"/kc/courses/{course_id}/parent-build", json={"model": "gpt-4.1"})
        assert started.status_code == 200, started.text
        assert started.json()["status"] == "running"
        assert {item["id"] for item in started.json()["pending"]} == {river, sea}
        assert started.json()["finished"] == []
        assert "blocks" not in started.text
        assert course_id in client.get("/kc/parent-builds").json()["courses"]

        stored = client.post(
            f"/kc/courses/{course_id}/parent-build/lesson",
            json={
                "node_id": river,
                "result": _lesson_draft(
                    misconceptions=[{"wrong_move": "The river is purple.", "broken_kc": "zz-sea"}],
                    blocks=[
                        {
                            "id": "blk_color",
                            "type": "topic_goal",
                            "data": {"topic": "color", "goal": "Recall the color"},
                        }
                    ]
                ),
            },
        )
        assert stored.status_code == 200, stored.text
        assert stored.json()["written"] is True
        finished_blocks = client.get(f"/kc/nodes/{river}").json()["blocks"]
        assert finished_blocks[0]["id"] == "blk_color"

        midway = client.get(f"/kc/courses/{course_id}/parent-build")
        assert midway.status_code == 200, midway.text
        assert midway.json()["status"] == "running"
        assert river in midway.json()["finished"]
        assert [item["id"] for item in midway.json()["pending"]] == [sea]
        assert client.get(f"/kc/nodes/{river}").json()["blocks"] == finished_blocks

        resumed = client.post(f"/kc/courses/{course_id}/parent-build/resume")
        assert resumed.status_code == 200, resumed.text
        assert resumed.json()["status"] == "running"
        assert [item["id"] for item in resumed.json()["pending"]] == [sea]
        assert client.get(f"/kc/nodes/{river}").json()["blocks"] == finished_blocks

        stopped = client.post(f"/kc/courses/{course_id}/parent-build/stop", json={"note": ""})
        assert stopped.status_code == 200, stopped.text
        assert stopped.json()["status"] == "stopped"
        assert course_id not in client.get("/kc/parent-builds").json()["courses"]
        assert client.get(f"/kc/nodes/{river}").json()["blocks"] == finished_blocks

        continued = client.post(f"/kc/courses/{course_id}/parent-build/resume")
        assert continued.status_code == 200, continued.text
        assert continued.json()["status"] == "running"
        assert [item["id"] for item in continued.json()["pending"]] == [sea]
        assert client.get(f"/kc/nodes/{river}").json()["blocks"] == finished_blocks
        assert client.get(f"/parents/{parent_id}/courses/{course_id}").json()["step"] == "build"

        rewrite = client.post(
            f"/kc/courses/{course_id}/parent-build/lesson",
            json={
                "node_id": river,
                "result": _lesson_draft(
                    misconceptions=[{"wrong_move": "The river is green.", "broken_kc": "zz-sea"}],
                    blocks=[
                        {
                            "id": "blk_width",
                            "type": "topic_goal",
                            "data": {"topic": "width", "goal": "Recall the width"},
                        }
                    ]
                ),
            },
        )
        assert rewrite.status_code == 409, rewrite.text
        assert rewrite.json()["detail"] == "That lesson is already written."
        assert client.get(f"/kc/nodes/{river}").json()["blocks"] == finished_blocks

        second = client.post(
            f"/kc/courses/{course_id}/parent-build/lesson",
            json={
                "node_id": sea,
                "result": _lesson_draft(
                    title="The sea",
                    misconceptions=[{"wrong_move": "The sea is fresh.", "broken_kc": "zz-river"}],
                    blocks=[
                        {
                            "id": "blk_salt",
                            "type": "topic_goal",
                            "data": {"topic": "salt", "goal": "Recall the salt"},
                        }
                    ],
                ),
            },
        )
        assert second.status_code == 200, second.text
        assert second.json()["written"] is True
        assert client.get(f"/kc/nodes/{river}").json()["blocks"] == finished_blocks
        done = client.get(f"/kc/courses/{course_id}/parent-build")
        assert done.json()["status"] == "done"
        assert done.json()["pending"] == []
        assert sea in done.json()["finished"]
        assert course_id not in client.get("/kc/parent-builds").json()["courses"]
        assert client.get(f"/kc/nodes/{sea}").json()["blocks"][0]["id"] == "blk_salt"
    finally:
        _drop_courses(course_id)
        _drop_parents(parent_id)


def _goals_spec() -> dict:
    spec = json.loads(GOALS_FIXTURE.read_text())
    spec["key_items"] = [
        "Unconditioned stimulus and response",
        "Conditioned stimulus and response",
        "Pairing a signal with the unconditioned stimulus",
    ]
    from tests.test_item_creator import with_depth_lines

    return with_depth_lines(spec)


def test_a_parent_can_edit_component_outcomes_and_depth_lines() -> None:
    parent_id = _parent()
    other_id = _parent()
    course_id = ""
    block_id = ""
    try:
        course_id = _draft(parent_id, "ZZ parent outcomes")["id"]
        opened = client.get(f"/parents/{parent_id}/courses/{course_id}")
        assert opened.status_code == 200, opened.text
        body = opened.json()
        assert body["lesson_format"] == "items"
        assert "steering_mode" not in body
        assert body["lessons"] == []

        pushed = client.post(
            f"/kc/courses/{course_id}/push",
            json={"components": [{"code": "zz-parent-goals", "title": "Classical conditioning"}]},
        )
        assert pushed.status_code == 200, pushed.text
        node_id = pushed.json()["components"][0]["id"]

        refused = client.post(
            f"/parents/{parent_id}/courses/{course_id}/publish",
            json={"title": "ZZ parent outcomes", "description": "Name the four parts.", "show_maker": True},
        )
        assert refused.status_code == 422, refused.text

        spec = _goals_spec()
        saved = client.put(
            f"/parents/{parent_id}/courses/{course_id}/lessons/{node_id}/goals",
            json={"learning_spec": spec},
        )
        assert saved.status_code == 200, saved.text
        stored = saved.json()["learning_spec"]
        assert stored["outcomes"][0]["text"]
        assert stored["outcomes"][0]["basic"]
        assert stored["outcomes"][0]["deeper"]
        assert stored["outcomes"][0]["expert"]
        assert stored["key_items"][0]["text"]
        assert stored["key_items"][0]["basic"]
        assert stored["finish_depth"] in {"basic", "deeper", "expert"}
        assert saved.json()["problems"] == []

        again = client.get(f"/parents/{parent_id}/courses/{course_id}").json()
        assert again["lessons"][0]["id"] == node_id
        assert again["lessons"][0]["learning_spec"]["outcomes"][0]["text"] == stored["outcomes"][0]["text"]
        assert "steering_mode" not in again

        edited = dict(spec)
        edited["outcomes"] = [dict(item) for item in spec.get("outcomes") or spec.get("items") or []]
        edited["outcomes"][0]["text"] = "Name the four parts of classical conditioning in a new example."
        edited["outcomes"][0]["deeper"] = "The child can say how pairing makes the signal cause the response."
        changed = client.put(
            f"/parents/{parent_id}/courses/{course_id}/lessons/{node_id}/goals",
            json={"learning_spec": edited},
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["learning_spec"]["outcomes"][0]["text"].startswith("Name the four parts")
        assert "pairing" in changed.json()["learning_spec"]["outcomes"][0]["deeper"]

        too_many = dict(edited)
        extra = dict(edited["outcomes"][0])
        too_many["outcomes"] = edited["outcomes"] + [
            {**extra, "id": "g4", "priority": "core"},
            {**extra, "id": "g5", "priority": "core"},
            {**extra, "id": "g6", "priority": "core"},
        ]
        capped = client.put(
            f"/parents/{parent_id}/courses/{course_id}/lessons/{node_id}/goals",
            json={"learning_spec": too_many},
        )
        assert capped.status_code == 422, capped.text

        other = client.put(
            f"/parents/{other_id}/courses/{course_id}/lessons/{node_id}/goals",
            json={"learning_spec": spec},
        )
        assert other.status_code == 403, other.text

        published = client.post(
            f"/parents/{parent_id}/courses/{course_id}/publish",
            json={"title": "ZZ parent outcomes", "description": "Name the four parts.", "show_maker": True},
        )
        assert published.status_code == 200, published.text
        assert published.json()["status"] == "published"
        assert published.json()["publish_gaps"] == []

        block_id = _block_draft(parent_id, "ZZ parent blocks stay")["id"]
        blocked = client.put(
            f"/parents/{parent_id}/courses/{block_id}/lessons/{uuid.uuid4()}/goals",
            json={"learning_spec": spec},
        )
        assert blocked.status_code == 422, blocked.text
    finally:
        _drop_courses(course_id, block_id)
        _drop_parents(parent_id, other_id)
