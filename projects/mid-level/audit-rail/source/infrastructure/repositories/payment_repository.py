from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from domain.entities.payment import Payment
from infrastructure.database.connection import SessionLocal
from infrastructure.models.delivery import Delivery as DeliveryModel
from infrastructure.models.payment import Payment as PaymentModel
from infrastructure.repositories.delivery_repository import SqlAlchemyDeliveryRepository

_PAYMENT_LOAD = (
    selectinload(PaymentModel.delivery).selectinload(DeliveryModel.address),
    selectinload(PaymentModel.delivery).selectinload(DeliveryModel.customer),
    selectinload(PaymentModel.delivery).selectinload(DeliveryModel.driver),
)


class SqlAlchemyPaymentRepository:
    def __init__(self, session_factory=SessionLocal):
        self._session_factory = session_factory

    def get_by_id(self, payment_id: int) -> Optional[Payment]:
        session = self._session_factory()
        try:
            row = session.scalars(
                select(PaymentModel)
                .where(PaymentModel.id == payment_id)
                .options(*_PAYMENT_LOAD)
            ).one_or_none()
            if row is None:
                return None
            return self._to_payment(row)
        finally:
            session.close()

    def save(self, payment: Payment) -> Payment:
        session = self._session_factory()
        try:
            row = self._upsert(session, payment.id)
            self._apply_payment(row, payment)
            session.commit()
            session.refresh(row)
            return self._to_payment(row)
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_by_delivery(self, delivery_id: int) -> List[Payment]:
        session = self._session_factory()
        try:
            rows = session.scalars(
                select(PaymentModel)
                .where(PaymentModel.delivery_id == delivery_id)
                .options(*_PAYMENT_LOAD)
            ).all()
            return [self._to_payment(row) for row in rows]
        finally:
            session.close()

    @staticmethod
    def _to_payment(row: PaymentModel) -> Payment:
        return Payment(
            id=row.id,
            delivery=SqlAlchemyDeliveryRepository._to_delivery(row.delivery),
            method=row.method,
            amount=row.amount,
            status=row.status,
            paid_at=row.paid_at,
            currency=row.currency,
        )

    @staticmethod
    def _apply_payment(row: PaymentModel, payment: Payment) -> None:
        row.delivery_id = payment.delivery.id
        row.method = payment.method
        row.amount = payment.amount
        row.status = payment.status
        row.paid_at = payment.paid_at
        row.currency = payment.currency

    @staticmethod
    def _upsert(session: Session, entity_id: int) -> PaymentModel:
        row = session.get(PaymentModel, entity_id)
        if row is None:
            row = PaymentModel(id=entity_id)
            session.add(row)
        return row
