"""reject payment sum mismatch

Revision ID: e7a41c8d2b90
Revises: c3f1a9b27e10
Create Date: 2026-12-05 21:28:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "e7a41c8d2b90"
down_revision: Union[str, None] = "c3f1a9b27e10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION audit_rail_payment_sum_matches_price()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
            affected_id bigint;
            affected_ids bigint[];
            payment_sum integer;
            delivery_price integer;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                affected_ids := ARRAY[OLD.delivery_id];
            ELSIF TG_OP = 'UPDATE' AND OLD.delivery_id IS DISTINCT FROM NEW.delivery_id THEN
                affected_ids := ARRAY[OLD.delivery_id, NEW.delivery_id];
            ELSE
                affected_ids := ARRAY[NEW.delivery_id];
            END IF;

            FOREACH affected_id IN ARRAY affected_ids LOOP
                SELECT COALESCE(SUM(amount), 0)
                INTO payment_sum
                FROM payments
                WHERE delivery_id = affected_id;

                SELECT price
                INTO delivery_price
                FROM deliveries
                WHERE id = affected_id;

                IF delivery_price IS NULL THEN
                    RAISE EXCEPTION 'delivery % must exist', affected_id;
                END IF;

                IF payment_sum IS DISTINCT FROM delivery_price THEN
                    RAISE EXCEPTION
                        'payment sum % for delivery % must equal price %',
                        payment_sum, affected_id, delivery_price;
                END IF;
            END LOOP;

            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;
            RETURN NEW;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER payments_sum_matches_delivery_price
        AFTER INSERT OR UPDATE OR DELETE ON payments
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW
        EXECUTE FUNCTION audit_rail_payment_sum_matches_price()
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS payments_sum_matches_delivery_price ON payments"
    )
    op.execute("DROP FUNCTION IF EXISTS audit_rail_payment_sum_matches_price()")
