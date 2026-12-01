"""Study participants' quiz answers, one per participant and question (ADR-091)."""

import sqlalchemy as sa
from alembic import op

revision = "0042_study_responses"
down_revision = "0041_study_participants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "study_responses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "participant_id",
            sa.Integer(),
            sa.ForeignKey("study_participants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("phase", sa.String(length=16), nullable=False),
        sa.Column(
            "quiz_id", sa.Integer(), sa.ForeignKey("quizzes.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("quiz_title", sa.String(length=200), nullable=False),
        sa.Column(
            "quiz_question_id",
            sa.Integer(),
            sa.ForeignKey("quiz_questions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("subtopic_id", sa.Integer(), nullable=True),
        sa.Column("question_type", sa.String(length=32), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column("passed_tests", sa.Integer(), nullable=True),
        sa.Column("total_tests", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "participant_id", "quiz_question_id", name="uq_study_responses_participant_question"
        ),
    )
    op.create_index("ix_study_responses_participant_id", "study_responses", ["participant_id"])


def downgrade() -> None:
    op.drop_index("ix_study_responses_participant_id", table_name="study_responses")
    op.drop_table("study_responses")
