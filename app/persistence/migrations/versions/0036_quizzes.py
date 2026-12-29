"""Static quizzes over an approved syllabus, separate from adaptive training (ADR-084)."""

import sqlalchemy as sa
from alembic import op

revision = "0036_quizzes"
down_revision = "0035_figure_controls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quizzes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "course_id",
            sa.Integer(),
            sa.ForeignKey("courses.id", ondelete="CASCADE", name="fk_quizzes_course_id_courses"),
            nullable=False,
        ),
        sa.Column(
            "curriculum_version_id",
            sa.Integer(),
            sa.ForeignKey(
                "curriculum_versions.id",
                ondelete="CASCADE",
                name="fk_quizzes_curriculum_version_id_curriculum_versions",
            ),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_quizzes_course_id", "quizzes", ["course_id"])
    op.create_index("ix_quizzes_curriculum_version_id", "quizzes", ["curriculum_version_id"])
    op.create_table(
        "quiz_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "quiz_id",
            sa.Integer(),
            sa.ForeignKey(
                "quizzes.id", ondelete="CASCADE", name="fk_quiz_questions_quiz_id_quizzes"
            ),
            nullable=False,
        ),
        sa.Column(
            "subtopic_id",
            sa.Integer(),
            sa.ForeignKey(
                "subtopics.id", ondelete="CASCADE", name="fk_quiz_questions_subtopic_id_subtopics"
            ),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("options_json", sa.Text(), nullable=False),
        sa.Column("correct_index", sa.Integer(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_quiz_questions_quiz_id", "quiz_questions", ["quiz_id"])
    op.create_index("ix_quiz_questions_subtopic_id", "quiz_questions", ["subtopic_id"])


def downgrade() -> None:
    op.drop_index("ix_quiz_questions_subtopic_id", table_name="quiz_questions")
    op.drop_index("ix_quiz_questions_quiz_id", table_name="quiz_questions")
    op.drop_table("quiz_questions")
    op.drop_index("ix_quizzes_curriculum_version_id", table_name="quizzes")
    op.drop_index("ix_quizzes_course_id", table_name="quizzes")
    op.drop_table("quizzes")
