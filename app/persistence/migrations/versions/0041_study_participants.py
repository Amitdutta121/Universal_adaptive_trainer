"""Study participant accounts and their login sessions (ADR-090)."""

import sqlalchemy as sa
from alembic import op

revision = "0041_study_participants"
down_revision = "0040_quiz_question_blueprints"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "study_participants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "course_id",
            sa.Integer(),
            sa.ForeignKey("courses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=16), nullable=False, unique=True),
        sa.Column("username", sa.String(length=32), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("hashed_password", sa.String(length=1024), nullable=False),
        sa.Column("arm", sa.String(length=16), nullable=False),
        sa.Column("steps_json", sa.Text(), nullable=False),
        sa.Column(
            "student_id",
            sa.Integer(),
            sa.ForeignKey("students.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("course_id", "username", name="uq_study_participants_course_username"),
        sa.UniqueConstraint("course_id", "email", name="uq_study_participants_course_email"),
    )
    op.create_index("ix_study_participants_course_id", "study_participants", ["course_id"])
    op.create_table(
        "study_sessions",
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
    op.create_index("ix_study_sessions_participant_id", "study_sessions", ["participant_id"])


def downgrade() -> None:
    op.drop_index("ix_study_sessions_participant_id", table_name="study_sessions")
    op.drop_table("study_sessions")
    op.drop_index("ix_study_participants_course_id", table_name="study_participants")
    op.drop_table("study_participants")
