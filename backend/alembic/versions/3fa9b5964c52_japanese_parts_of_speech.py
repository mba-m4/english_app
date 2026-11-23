"""japanese parts of speech

Revision ID: 3fa9b5964c52
Revises: 90fb3c917f57
Create Date: 2026-11-23 22:15:48.915466

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.services.parts_of_speech import to_japanese

# revision identifiers, used by Alembic.
revision: str = "3fa9b5964c52"
down_revision: str | Sequence[str] | None = "90fb3c917f57"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Rewrite every stored part of speech in the app's Japanese set (noun → 名詞)."""
    bind = op.get_bind()
    for table in ("vocab_meanings", "word_candidates"):
        rows = bind.execute(
            sa.text(f"SELECT DISTINCT part_of_speech FROM {table} WHERE part_of_speech IS NOT NULL")
        ).scalars()
        for label in list(rows):
            japanese = to_japanese(label)
            if japanese != label:
                bind.execute(
                    sa.text(
                        f"UPDATE {table} SET part_of_speech = :new WHERE part_of_speech = :old"
                    ),
                    {"new": japanese, "old": label},
                )


def downgrade() -> None:
    """The English labels are not kept, so there is nothing to restore."""
