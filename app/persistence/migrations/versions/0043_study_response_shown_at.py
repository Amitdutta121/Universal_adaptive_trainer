"""When each study quiz question was shown, so time per question can be analysed (ADR-091)."""

import sqlalchemy as sa
from alembic import op

revision = "0043_study_response_shown_at"
down_revision = "0042_study_responses"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("study_responses") as batch:
        batch.add_column(sa.Column("shown_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("study_responses") as batch:
        batch.drop_column("shown_at")
