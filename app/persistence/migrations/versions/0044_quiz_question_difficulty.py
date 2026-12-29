"""Quiz questions carry a difficulty, and study answers copy it (ADR-093)."""

import sqlalchemy as sa
from alembic import op

revision = "0044_quiz_question_difficulty"
down_revision = "0043_study_response_shown_at"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("quiz_questions") as batch:
        batch.add_column(sa.Column("difficulty", sa.String(length=16), nullable=True))
    with op.batch_alter_table("study_responses") as batch:
        batch.add_column(sa.Column("difficulty", sa.String(length=16), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("study_responses") as batch:
        batch.drop_column("difficulty")
    with op.batch_alter_table("quiz_questions") as batch:
        batch.drop_column("difficulty")
