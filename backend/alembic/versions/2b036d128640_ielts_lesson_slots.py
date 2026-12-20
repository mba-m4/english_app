"""ielts lesson slots

Revision ID: 2b036d128640
Revises: a60d458393a9
Create Date: 2026-12-20 20:26:59.292152

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.data.curriculum import IELTS_SYLLABUS

# revision identifiers, used by Alembic.
revision: str = "2b036d128640"
down_revision: str | Sequence[str] | None = "a60d458393a9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Lay out the IELTS lesson slots in parts laid out before they had any.

    A slot whose title a lesson of the part already has (one Claude added) is skipped; the
    rest take their place in the syllabus order. A database without IELTS chapters yet gets
    them, slots included, on first look."""
    bind = op.get_bind()
    for key, _, lessons in IELTS_SYLLABUS:
        chapter_id = bind.execute(
            sa.text("SELECT id FROM curriculum_chapters WHERE course = 'ielts' AND key = :key"),
            {"key": key},
        ).scalar()
        if chapter_id is None:
            continue
        titles = set(
            bind.execute(
                sa.text("SELECT title FROM lessons WHERE chapter_id = :id"), {"id": chapter_id}
            ).scalars()
        )
        for position, (title, cefr) in enumerate(lessons):
            if title in titles:
                continue
            bind.execute(
                sa.text(
                    "INSERT INTO lessons (chapter_id, title, cefr, position)"
                    " VALUES (:chapter_id, :title, :cefr, :position)"
                ),
                {"chapter_id": chapter_id, "title": title, "cefr": cefr, "position": position},
            )


def downgrade() -> None:
    """Remove the slots still empty and unread (written lessons stay)."""
    bind = op.get_bind()
    for key, _, lessons in IELTS_SYLLABUS:
        for title, _ in lessons:
            bind.execute(
                sa.text(
                    "DELETE FROM lessons WHERE body IS NULL AND title = :title AND chapter_id IN"
                    " (SELECT id FROM curriculum_chapters WHERE course = 'ielts' AND key = :key)"
                ),
                {"title": title, "key": key},
            )
