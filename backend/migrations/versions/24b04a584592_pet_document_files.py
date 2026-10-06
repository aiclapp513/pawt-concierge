"""pet document files

Revision ID: 24b04a584592
Revises: bed17ea9f855
Create Date: 2026-10-06 20:26:18.871762

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "24b04a584592"
down_revision: str | Sequence[str] | None = "bed17ea9f855"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Uploaded files now live in the table itself. Nothing used pet_documents before this,
    # so the new required columns need no defaults. Batch mode keeps SQLite happy.
    with op.batch_alter_table("pet_documents") as batch:
        batch.add_column(sa.Column("title", sa.String(length=160), nullable=False))
        batch.add_column(sa.Column("filename", sa.String(length=255), nullable=False))
        batch.add_column(sa.Column("content_type", sa.String(length=80), nullable=False))
        batch.add_column(sa.Column("size_bytes", sa.Integer(), nullable=False))
        batch.add_column(sa.Column("data", sa.LargeBinary(), nullable=False))
        batch.drop_column("file_url")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM pet_documents")
    with op.batch_alter_table("pet_documents") as batch:
        batch.add_column(sa.Column("file_url", sa.String(length=500), nullable=False))
        batch.drop_column("data")
        batch.drop_column("size_bytes")
        batch.drop_column("content_type")
        batch.drop_column("filename")
        batch.drop_column("title")
