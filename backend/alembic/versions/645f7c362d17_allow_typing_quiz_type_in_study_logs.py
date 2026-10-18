"""allow typing quiz type in study_logs

Revision ID: 645f7c362d17
Revises: 0c65264f6687
Create Date: 2026-10-18 22:43:48.652128

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "645f7c362d17"
down_revision: str | Sequence[str] | None = "0c65264f6687"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("study_logs", schema=None) as batch_op:
        batch_op.drop_constraint("ck_study_logs_quiz_type", type_="check")
        batch_op.create_check_constraint(
            "ck_study_logs_quiz_type", "quiz_type IN ('ja_to_en', 'en_to_ja', 'ja_to_en_input')"
        )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM study_logs WHERE quiz_type = 'ja_to_en_input'")
    with op.batch_alter_table("study_logs", schema=None) as batch_op:
        batch_op.drop_constraint("ck_study_logs_quiz_type", type_="check")
        batch_op.create_check_constraint(
            "ck_study_logs_quiz_type", "quiz_type IN ('ja_to_en', 'en_to_ja')"
        )
