"""Focused training runs: one topic, a question limit (ADR-085)."""

import sqlalchemy as sa
from alembic import op

revision = "0037_focused_sessions"
down_revision = "0036_quizzes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("training_sessions") as batch:
        batch.add_column(sa.Column("focus_topic_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("question_limit", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_training_sessions_focus_topic_id_topics",
            "topics",
            ["focus_topic_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("training_sessions") as batch:
        batch.drop_constraint("fk_training_sessions_focus_topic_id_topics", type_="foreignkey")
        batch.drop_column("question_limit")
        batch.drop_column("focus_topic_id")
