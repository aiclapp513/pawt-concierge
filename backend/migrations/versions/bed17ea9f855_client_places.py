"""client places

Revision ID: bed17ea9f855
Revises: d558f1a39cf5
Create Date: 2026-10-06 19:01:16.094860

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "bed17ea9f855"
down_revision: str | Sequence[str] | None = "d558f1a39cf5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "client_providers", sa.Column("contact_name", sa.String(length=120), nullable=True)
    )
    op.add_column(
        "client_providers",
        sa.Column("is_preferred", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    # Batch mode so SQLite (local runs) can add the foreign key too.
    with op.batch_alter_table("providers") as batch:
        batch.add_column(sa.Column("created_by_user_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            op.f("fk_providers_created_by_user_id_users"),
            "users",
            ["created_by_user_id"],
            ["id"],
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("providers") as batch:
        batch.drop_constraint(op.f("fk_providers_created_by_user_id_users"), type_="foreignkey")
        batch.drop_column("created_by_user_id")
    op.drop_column("client_providers", "is_preferred")
    op.drop_column("client_providers", "contact_name")
