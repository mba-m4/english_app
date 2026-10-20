"""allow flashcard cloze and speaking quiz types

Revision ID: 4707e253cd98
Revises: 645f7c362d17
Create Date: 2026-10-20 18:04:34.066225

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4707e253cd98"
down_revision: str | Sequence[str] | None = "645f7c362d17"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


OLD = "quiz_type IN ('ja_to_en', 'en_to_ja', 'ja_to_en_input')"
NEW = "quiz_type IN ('ja_to_en', 'en_to_ja', 'ja_to_en_input', 'flashcard', 'cloze', 'speaking')"


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("study_logs", schema=None) as batch_op:
        batch_op.drop_constraint("ck_study_logs_quiz_type", type_="check")
        batch_op.create_check_constraint("ck_study_logs_quiz_type", NEW)


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM study_logs WHERE quiz_type IN ('flashcard', 'cloze', 'speaking')")
    with op.batch_alter_table("study_logs", schema=None) as batch_op:
        batch_op.drop_constraint("ck_study_logs_quiz_type", type_="check")
        batch_op.create_check_constraint("ck_study_logs_quiz_type", OLD)
