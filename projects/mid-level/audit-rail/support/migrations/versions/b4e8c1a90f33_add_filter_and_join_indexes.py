"""add indexes for filters and joins

Revision ID: b4e8c1a90f33
Revises: a91c0e5b7d22
Create Date: 2026-12-05 22:50:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "b4e8c1a90f33"
down_revision: Union[str, None] = "a91c0e5b7d22"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_deliveries_customer_id", "deliveries", ["customer_id"])
    op.create_index("ix_deliveries_driver_id", "deliveries", ["driver_id"])
    op.create_index("ix_deliveries_date", "deliveries", ["date"])
    op.create_index("ix_deliveries_payment_status", "deliveries", ["payment_status"])
    op.create_index("ix_payments_delivery_id", "payments", ["delivery_id"])
    op.create_index("ix_payments_status", "payments", ["status"])
    op.create_index("ix_payments_refunded", "payments", ["refunded"])
    op.create_index("ix_occurrences_delivery_id", "occurrences", ["delivery_id"])


def downgrade() -> None:
    op.drop_index("ix_occurrences_delivery_id", table_name="occurrences")
    op.drop_index("ix_payments_refunded", table_name="payments")
    op.drop_index("ix_payments_status", table_name="payments")
    op.drop_index("ix_payments_delivery_id", table_name="payments")
    op.drop_index("ix_deliveries_payment_status", table_name="deliveries")
    op.drop_index("ix_deliveries_date", table_name="deliveries")
    op.drop_index("ix_deliveries_driver_id", table_name="deliveries")
    op.drop_index("ix_deliveries_customer_id", table_name="deliveries")
