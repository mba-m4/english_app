"""study words instead of expressions

Revision ID: 6c7ec1fd8a9f
Revises: 51636138ec34
Create Date: 2026-10-25 18:54:14.138312

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "6c7ec1fd8a9f"
down_revision: str | Sequence[str] | None = "51636138ec34"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


QUIZ_TYPES = (
    "quiz_type IN ('ja_to_en', 'en_to_ja', 'ja_to_en_input', 'flashcard', 'cloze', 'speaking')"
)


def _create_tables(target: str) -> None:
    # target: "vocab_items" (words) or "expressions" (phrases, before the word book).
    column = "vocab_item_id" if target == "vocab_items" else "expression_id"
    op.create_table(
        "study_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(column, sa.Integer(), nullable=False),
        sa.Column("interval_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ease_factor", sa.Double(), server_default="2.5", nullable=False),
        sa.Column("repetitions", sa.Integer(), server_default="0", nullable=False),
        sa.Column("due_date", sa.Date(), server_default=sa.text("(CURRENT_DATE)"), nullable=False),
        sa.Column("last_reviewed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint([column], [f"{target}.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(column),
    )
    with op.batch_alter_table("study_items", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_study_items_due_date"), ["due_date"], unique=False)

    op.create_table(
        "study_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("study_item_id", sa.Integer(), nullable=False),
        sa.Column("result", sa.String(), nullable=False),
        sa.Column("quiz_type", sa.String(), nullable=False),
        sa.Column("response_time_ms", sa.Integer(), nullable=True),
        sa.Column(
            "answered_at",
            sa.DateTime(),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(QUIZ_TYPES, name="ck_study_logs_quiz_type"),
        sa.CheckConstraint(
            "result IN ('correct', 'incorrect', 'skip')", name="ck_study_logs_result"
        ),
        sa.ForeignKeyConstraint(["study_item_id"], ["study_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("study_logs", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_study_logs_study_item_id"), ["study_item_id"], unique=False
        )


def _drop_tables() -> None:
    with op.batch_alter_table("study_logs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_study_logs_study_item_id"))
    op.drop_table("study_logs")
    with op.batch_alter_table("study_items", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_study_items_due_date"))
    op.drop_table("study_items")


def upgrade() -> None:
    """Study words and idioms instead of phrases.

    Progress on phrases does not map onto words, so the study history starts over.
    """
    _drop_tables()
    _create_tables("vocab_items")


def downgrade() -> None:
    """Downgrade schema (the word study history is dropped)."""
    _drop_tables()
    _create_tables("expressions")
