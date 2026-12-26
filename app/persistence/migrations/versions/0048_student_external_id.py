"""``students.external_id``: the gateway user a classroom learner belongs to (ADR-106).

Nullable: password-mode learners have none.
"""

import sqlalchemy as sa
from alembic import op

revision = "0048_student_external_id"
down_revision = "0047_header_auth_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("students", sa.Column("external_id", sa.Uuid(), nullable=True))
    op.create_index("ix_students_external_id", "students", ["external_id"])


def downgrade() -> None:
    op.drop_index("ix_students_external_id", table_name="students")
    op.drop_column("students", "external_id")
