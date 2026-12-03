"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

uuid = postgresql.UUID(as_uuid=True)
timestamp = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
    )
    op.create_table(
        "drivers",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
    )
    op.create_table(
        "deliveries",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("customer_id", uuid, sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("driver_id", uuid, sa.ForeignKey("drivers.id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("occurred_at", timestamp, nullable=False),
        sa.Column("refunded_at", timestamp),
    )
    op.create_index("ix_deliveries_status_occurred_at", "deliveries", ["status", "occurred_at"])
    op.create_index("ix_deliveries_customer_id", "deliveries", ["customer_id"])
    op.create_index("ix_deliveries_driver_id", "deliveries", ["driver_id"])
    op.create_table(
        "incidents",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("delivery_id", uuid, sa.ForeignKey("deliveries.id"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("note", sa.String(240), nullable=False),
    )
    op.create_table(
        "refunds",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("delivery_id", uuid, sa.ForeignKey("deliveries.id"), nullable=False),
        sa.Column("reason", sa.String(240), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("refunds")
    op.drop_table("incidents")
    op.drop_index("ix_deliveries_driver_id", table_name="deliveries")
    op.drop_index("ix_deliveries_customer_id", table_name="deliveries")
    op.drop_index("ix_deliveries_status_occurred_at", table_name="deliveries")
    op.drop_table("deliveries")
    op.drop_table("drivers")
    op.drop_table("customers")
