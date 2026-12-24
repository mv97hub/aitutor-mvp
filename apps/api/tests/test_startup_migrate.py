"""The API applies pending schema revisions when it starts."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.database import SessionLocal, database_url
from app.main import app
from app.migrate import upgrade_database
from app.seed import seed


def _alembic_config() -> Config:
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["configure_logger"] = False
    return config


def _column_names() -> set[str]:
    engine = create_engine(database_url())
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'kc_messages'"
            )
        )
        return {row[0] for row in rows}


def test_startup_adds_kc_messages_diagram_when_the_database_is_behind() -> None:
    config = _alembic_config()
    command.downgrade(config, "064_depth_lines")
    try:
        assert "diagram" not in _column_names()
        with TestClient(app) as client:
            revision = client.get("/health/revision")
            assert revision.status_code == 200, revision.text
            assert revision.json()["database_revisions"] == ["067_adult_18_plus_audience"]
        assert "diagram" in _column_names()
    finally:
        upgrade_database()
        db = SessionLocal()
        try:
            seed(db)
        finally:
            db.close()
