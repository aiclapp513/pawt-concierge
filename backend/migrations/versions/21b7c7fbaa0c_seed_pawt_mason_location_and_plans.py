"""seed PAWT Mason location and plans

Revision ID: 21b7c7fbaa0c
Revises: 76dd9655dd5c
Create Date: 2026-10-04 14:13:48.689063

"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "21b7c7fbaa0c"
down_revision: str | Sequence[str] | None = "76dd9655dd5c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


MASON_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")

locations = sa.table(
    "locations",
    sa.column("id", sa.Uuid()),
    sa.column("name", sa.String),
    sa.column("base_address", sa.String),
    sa.column("base_lat", sa.Float),
    sa.column("base_lng", sa.Float),
    sa.column("service_radius_miles", sa.Float),
    sa.column("timezone", sa.String),
    sa.column("is_active", sa.Boolean),
)

plans = sa.table(
    "plans",
    sa.column("id", sa.Uuid()),
    sa.column("location_id", sa.Uuid()),
    sa.column("code", sa.String),
    sa.column("name", sa.String),
    sa.column("monthly_fee_cents", sa.Integer),
    sa.column("included_trips_per_month", sa.Integer),
    sa.column("per_mile_cents", sa.Integer),
    sa.column("waiting_included", sa.Boolean),
    sa.column("wait_first_block_minutes", sa.Integer),
    sa.column("wait_first_block_cents", sa.Integer),
    sa.column("wait_extra_block_minutes", sa.Integer),
    sa.column("wait_extra_block_cents", sa.Integer),
)

PLAN_ROWS = [
    # code, name, monthly fee, included trips (None = unlimited), waiting included
    ("A", "Plan A", 2500, 0, False),
    ("B", "Plan B", 4000, 2, False),
    ("C", "Plan C", 5000, None, True),
]


def upgrade() -> None:
    """Upgrade schema."""
    op.bulk_insert(
        locations,
        [
            {
                "id": MASON_ID,
                # Placeholder base until Monty's real start address is set in admin.
                "name": "PAWT Mason",
                "base_address": "Mason, OH 45040",
                "base_lat": 39.3600,
                "base_lng": -84.3099,
                "service_radius_miles": 25,
                "timezone": "America/New_York",
                "is_active": True,
            }
        ],
    )
    op.bulk_insert(
        plans,
        [
            {
                "id": uuid.UUID(f"00000000-0000-4000-8000-0000000001{i:02d}"),
                "location_id": MASON_ID,
                "code": code,
                "name": name,
                "monthly_fee_cents": fee,
                "included_trips_per_month": trips,
                "per_mile_cents": 175,
                "waiting_included": waiting_included,
                "wait_first_block_minutes": 30,
                "wait_first_block_cents": 1500,
                "wait_extra_block_minutes": 15,
                "wait_extra_block_cents": 1500,
            }
            for i, (code, name, fee, trips, waiting_included) in enumerate(PLAN_ROWS)
        ],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(plans.delete().where(plans.c.location_id == MASON_ID))
    op.execute(locations.delete().where(locations.c.id == MASON_ID))
