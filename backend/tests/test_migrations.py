from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.core.db import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_upgrade_head_matches_models(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'migrate.db'}"
    monkeypatch.setattr("app.core.config.settings.database_url", db_url)

    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()

    assert diff == []


@pytest.mark.parametrize("quiz_type", ["ja_to_en_input", "flashcard", "cloze", "speaking"])
def test_migrated_study_logs_accept_every_quiz_type(
    quiz_type: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_url = f"sqlite:///{tmp_path / 'migrate.db'}"
    monkeypatch.setattr("app.core.config.settings.database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO study_logs (study_item_id, result, quiz_type)"
                " VALUES (1, 'correct', :quiz_type)"
            ),
            {"quiz_type": quiz_type},
        )
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    "INSERT INTO study_logs (study_item_id, result, quiz_type)"
                    " VALUES (1, 'correct', 'nonsense')"
                )
            )
    engine.dispose()
