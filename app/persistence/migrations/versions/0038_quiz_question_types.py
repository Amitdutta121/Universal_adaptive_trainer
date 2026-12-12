"""Quiz questions of every question type, stored like bank questions (ADR-086).

Existing multiple-choice rows move their options and answer index into ``content_json``.
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0038_quiz_question_types"
down_revision = "0037_focused_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("quiz_questions") as batch:
        batch.add_column(sa.Column("question_type", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("content_json", sa.Text(), nullable=True))
        batch.add_column(sa.Column("tests", sa.Text(), nullable=True))
    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, prompt, options_json, correct_index, explanation FROM quiz_questions")
    ).fetchall()
    for row in rows:
        content = {
            "prompt": row.prompt,
            "options": json.loads(row.options_json or "[]"),
            "correct_option_index": row.correct_index,
            "explanation": row.explanation,
        }
        connection.execute(
            sa.text(
                "UPDATE quiz_questions SET question_type = 'multiple_choice', "
                "content_json = :content WHERE id = :id"
            ),
            {"content": json.dumps(content), "id": row.id},
        )
    with op.batch_alter_table("quiz_questions") as batch:
        batch.alter_column("question_type", existing_type=sa.String(length=32), nullable=False)
        batch.alter_column("content_json", existing_type=sa.Text(), nullable=False)
        batch.drop_column("options_json")
        batch.drop_column("correct_index")


def downgrade() -> None:
    with op.batch_alter_table("quiz_questions") as batch:
        batch.add_column(sa.Column("options_json", sa.Text(), nullable=True))
        batch.add_column(sa.Column("correct_index", sa.Integer(), nullable=True))
    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, question_type, content_json FROM quiz_questions")
    ).fetchall()
    for row in rows:
        content = json.loads(row.content_json or "{}")
        if row.question_type != "multiple_choice":
            connection.execute(sa.text("DELETE FROM quiz_questions WHERE id = :id"), {"id": row.id})
            continue
        connection.execute(
            sa.text(
                "UPDATE quiz_questions SET options_json = :options, correct_index = :index "
                "WHERE id = :id"
            ),
            {
                "options": json.dumps(content.get("options", [])),
                "index": content.get("correct_option_index", 0),
                "id": row.id,
            },
        )
    with op.batch_alter_table("quiz_questions") as batch:
        batch.alter_column("options_json", existing_type=sa.Text(), nullable=False)
        batch.alter_column("correct_index", existing_type=sa.Integer(), nullable=False)
        batch.drop_column("tests")
        batch.drop_column("content_json")
        batch.drop_column("question_type")
