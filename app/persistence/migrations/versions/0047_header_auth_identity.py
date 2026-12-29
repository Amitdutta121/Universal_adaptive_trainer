"""Gateway (Keycloak) identities: ``external_id`` on professors and study participants (ADR-105).

Also a participant's ``display_name``. All nullable, so password-mode accounts are untouched.
"""

import sqlalchemy as sa
from alembic import op

revision = "0047_header_auth_identity"
down_revision = "0046_study_password_resets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("user") as batch:
        batch.add_column(sa.Column("external_id", sa.Uuid(), nullable=True))
        batch.create_unique_constraint("uq_user_external_id", ["external_id"])
    with op.batch_alter_table("study_participants") as batch:
        batch.add_column(sa.Column("external_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("display_name", sa.String(length=80), nullable=True))
        batch.create_unique_constraint(
            "uq_study_participants_course_external_id", ["course_id", "external_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("study_participants") as batch:
        batch.drop_constraint("uq_study_participants_course_external_id", type_="unique")
        batch.drop_column("display_name")
        batch.drop_column("external_id")
    with op.batch_alter_table("user") as batch:
        batch.drop_constraint("uq_user_external_id", type_="unique")
        batch.drop_column("external_id")
