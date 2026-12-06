"""allow a pending delivery to carry a partial payment balance

Revision ID: a91c0e5b7d22
Revises: e7a41c8d2b90
Create Date: 2026-12-05 22:40:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "a91c0e5b7d22"
down_revision: Union[str, None] = "e7a41c8d2b90"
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
            delivery_status varchar;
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
                WHERE delivery_id = affected_id
                  AND status <> 'cancelled';

                SELECT price, payment_status
                INTO delivery_price, delivery_status
                FROM deliveries
                WHERE id = affected_id;

                IF NOT FOUND THEN
                    CONTINUE;
                END IF;

                IF delivery_status = 'pending' THEN
                    IF payment_sum > delivery_price THEN
                        RAISE EXCEPTION
                            'payment sum % for delivery % exceeds price %',
                            payment_sum, affected_id, delivery_price;
                    END IF;
                ELSIF payment_sum IS DISTINCT FROM delivery_price THEN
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
        UPDATE deliveries AS delivery
        SET payment_status = 'pending'
        WHERE delivery.payment_status = 'paid'
          AND (
              SELECT COALESCE(SUM(payment.amount), 0)
              FROM payments AS payment
              WHERE payment.delivery_id = delivery.id
                AND payment.status <> 'cancelled'
          ) IS DISTINCT FROM delivery.price
        """
    )


def downgrade() -> None:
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
