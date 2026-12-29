"""Study participants can reset a forgotten password by email (ADR-103)."""

import sqlalchemy as sa
from alembic import op

revision = "0046_study_password_resets"
down_revision = "0045_course_question_type_weights"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "study_password_resets",
        sa.Column("token_hash", sa.String(length=64), primary_key=True),
        sa.Column(
            "participant_id",
            sa.Integer(),
            sa.ForeignKey("study_participants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_study_password_resets_participant_id", "study_password_resets", ["participant_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_study_password_resets_participant_id", table_name="study_password_resets")
    op.drop_table("study_password_resets")
