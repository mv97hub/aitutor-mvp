"""Bring the database schema up to the revisions this API expects.

The paid API runs `alembic upgrade head` in pre-deploy. The research API is a
Free web service, and Free cannot run a pre-deploy command, so a merge that
adds a revision would otherwise leave the live schema behind the code.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config

_API_DIR = Path(__file__).resolve().parents[1]


def upgrade_database() -> None:
    config = Config(str(_API_DIR / "alembic.ini"))
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")
