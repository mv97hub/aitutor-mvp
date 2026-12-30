"""Student catalog routes. Seed inserts learners and does not write courses."""

from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.database import SessionLocal
from app.main import app
from app.models import Course, Session as TutorSession, Student
from app.seed import seed
from app.tutor_profile import reset_default_profile

client = TestClient(app)


def setup_function() -> None:
    db = SessionLocal()
    try:
        db.execute(delete(TutorSession))
        db.commit()
        seed(db)
        reset_default_profile(db)
        db.commit()
    finally:
        db.close()


def _drop_named(name: str) -> None:
    db = SessionLocal()
    try:
        db.execute(delete(Student).where(Student.display_name == name))
        db.commit()
    finally:
        db.close()


def test_health_and_roster() -> None:
    assert client.get("/health").json() == {"ok": True}
    roster = client.get("/students").json()
    names = [student["display_name"] for student in roster]
    assert names[:4] == ["Iron Man", "Storm", "Spider-Man", "Wolverine"]
    assert roster[1]["age_band"] == "9-11"


def test_create_student_keeps_layer_2_apart_from_tutor_settings() -> None:
    _drop_named("Ada Lovelace")
    created = client.post(
        "/students",
        json={
            "display_name": "Ada Lovelace",
            "age": 12,
            "reading_level": "grade-level",
            "modality": "visual",
            "interests": ["patterns"],
            "tutor_persona": "Custom Commander",
            "tutor_lexicon": "visual-spatial",
            "tutor_metaphors": "hinges",
            "tutor_sidekick": "a rookie",
            "tutor_socratic_strictness": "balanced",
            "tutor_struggle_window": "minimum",
            "tutor_anti_spoiler": True,
            "tutor_pacing": "short-turns-one-question",
        },
    )
    assert created.status_code == 200
    body = created.json()
    assert body["slug"] == "ada-lovelace"
    assert body["age_band"] == "12-14"
    assert body["reading_level"] == "grade-level"
    assert body["interests"] == ["patterns"]
    assert body["tutor_persona"] == "Custom Commander"
    try:
        blank = client.post("/students", json={"display_name": "   ", "age": 10})
        assert blank.status_code == 422
        defaults = client.get("/profile-defaults", params={"age": 16}).json()
        assert "Moderator" in defaults["tutor_persona"]
        assert defaults["reading_level"] == "high-school"
        named = client.post("/students", json={"display_name": "Grace Hopper", "age": 10})
        assert named.status_code == 200
        assert named.json()["reading_level"] == "middle-grade"
        assert "Co-Explorer" in named.json()["tutor_persona"]
        patched = client.patch(
            f"/students/{named.json()['id']}",
            json={
                "reading_level": "early-reader",
                "modality": "hands-on",
                "interests": ["ships"],
                "tutor_persona": "Harbor Guide",
                "tutor_lexicon": "short concrete words",
                "tutor_metaphors": "ships and maps",
                "tutor_sidekick": "a cabin kid",
                "tutor_socratic_strictness": "balanced",
                "tutor_struggle_window": "minimum",
                "tutor_anti_spoiler": True,
                "tutor_pacing": "short-turns-one-question",
            },
        )
        assert patched.status_code == 200
        assert patched.json()["reading_level"] == "early-reader"
        assert patched.json()["interests"] == ["ships"]
        assert patched.json()["tutor_persona"] == "Harbor Guide"
        assert patched.json()["age"] == 10
        aged = client.patch(f"/students/{named.json()['id']}", json={"age": 11})
        assert aged.status_code == 200
        assert aged.json()["age"] == 11
        assert aged.json()["reading_level"] == "early-reader"
        too_young = client.patch(f"/students/{named.json()['id']}", json={"age": 3})
        assert too_young.status_code == 422
    finally:
        _drop_named("Ada Lovelace")
        _drop_named("Grace Hopper")


def test_seed_inserts_learners_and_does_not_write_courses() -> None:
    db = SessionLocal()
    try:
        before = db.scalar(select(func.count()).select_from(Course))
        first = seed(db)
        second = seed(db)
        assert first["courses_created"] == 0
        assert second["students_created"] == 0
        assert second["courses_created"] == 0
        assert db.scalar(select(func.count()).select_from(Course)) == before
        storm = db.scalar(select(Student).where(Student.slug == "storm"))
        assert storm is not None
        storm.tutor_persona = ""
        storm.tutor_lexicon = ""
        storm.tutor_metaphors = ""
        storm.tutor_sidekick = ""
        storm.tutor_pacing = ""
        db.commit()
        seed(db)
        db.refresh(storm)
        assert storm.tutor_persona == ""
        assert storm.tutor_pacing == ""
        assert storm.age == 10
        assert (storm.reading_level or "").strip()
    finally:
        db.close()


def test_one_tutor_profile_is_readable() -> None:
    current = client.get("/tutor-profile")
    assert current.status_code == 200
    assert current.json()["instructive"] == 3
    rejected = client.put("/tutor-profile", json={"persona": "not-a-persona"})
    assert rejected.status_code == 422
