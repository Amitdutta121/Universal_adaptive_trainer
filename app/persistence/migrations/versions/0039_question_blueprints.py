"""Question blueprints (ADR-086): a question names its blueprint; a course its enabled ones.

``questions.blueprint_id`` is ``NULL`` for every question written before blueprints (they keep
the ``question_type`` path); ``courses.allowed_blueprints_json`` is ``NULL`` for a course that
has not chosen blueprints. No data is migrated.
"""

import sqlalchemy as sa
from alembic import op

revision = "0039_question_blueprints"
down_revision = "0038_quiz_question_types"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("questions") as batch:
        batch.add_column(sa.Column("blueprint_id", sa.String(length=64), nullable=True))
        batch.create_index("ix_questions_blueprint_id", ["blueprint_id"])
    with op.batch_alter_table("courses") as batch:
        batch.add_column(sa.Column("allowed_blueprints_json", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.drop_column("allowed_blueprints_json")
    with op.batch_alter_table("questions") as batch:
        batch.drop_index("ix_questions_blueprint_id")
        batch.drop_column("blueprint_id")
