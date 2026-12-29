"""Courses carry a question-type mix: a draw weight per question type (ADR-101)."""

import sqlalchemy as sa
from alembic import op

revision = "0045_course_question_type_weights"
down_revision = "0044_quiz_question_difficulty"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.add_column(sa.Column("question_type_weights_json", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.drop_column("question_type_weights_json")
