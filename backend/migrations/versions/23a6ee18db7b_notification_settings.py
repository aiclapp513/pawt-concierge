"""notification settings

Revision ID: 23a6ee18db7b
Revises: 24b04a584592
Create Date: 2026-10-06 21:38:47.947880

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "23a6ee18db7b"
down_revision: str | Sequence[str] | None = "24b04a584592"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "notification_settings",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("trip_sms", sa.Boolean(), nullable=False),
        sa.Column("trip_email", sa.Boolean(), nullable=False),
        sa.Column("reminder_sms", sa.Boolean(), nullable=False),
        sa.Column("reminder_email", sa.Boolean(), nullable=False),
        sa.Column("billing_sms", sa.Boolean(), nullable=False),
        sa.Column("billing_email", sa.Boolean(), nullable=False),
        sa.Column("sms_to_alt_phone", sa.Boolean(), nullable=False),
        sa.Column("email_to_alt_email", sa.Boolean(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_notification_settings_location_id_locations"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_notification_settings_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notification_settings")),
        sa.UniqueConstraint("user_id", name=op.f("uq_notification_settings_user_id")),
    )
    op.create_index(
        op.f("ix_notification_settings_location_id"),
        "notification_settings",
        ["location_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_notification_settings_location_id"), table_name="notification_settings")
    op.drop_table("notification_settings")
