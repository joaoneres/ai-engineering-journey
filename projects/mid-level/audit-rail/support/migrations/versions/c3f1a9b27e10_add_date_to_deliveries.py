"""add date to deliveries

Revision ID: c3f1a9b27e10
Revises: 8bb3288a0d00
Create Date: 2026-12-05 21:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3f1a9b27e10"
down_revision: Union[str, None] = "8bb3288a0d00"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "deliveries",
        sa.Column(
            "date",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.alter_column("deliveries", "date", server_default=None)


def downgrade() -> None:
    op.drop_column("deliveries", "date")
