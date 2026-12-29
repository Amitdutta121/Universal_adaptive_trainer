"""Quiz questions name their blueprint (ADR-086).

``quiz_questions.blueprint_id`` is ``NULL`` for a quiz question of a legacy question type, which
keeps the ``question_type`` path. No data is migrated.
"""

import sqlalchemy as sa
from alembic import op

revision = "0040_quiz_question_blueprints"
down_revision = "0039_question_blueprints"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("quiz_questions") as batch:
        batch.add_column(sa.Column("blueprint_id", sa.String(length=64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("quiz_questions") as batch:
        batch.drop_column("blueprint_id")
