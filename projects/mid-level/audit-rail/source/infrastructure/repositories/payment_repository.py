from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from domain.entities.payment import Payment
from infrastructure.database.postgres import SessionLocal
from infrastructure.models.delivery import Delivery as DeliveryModel
from infrastructure.models.payment import Payment as PaymentModel
from infrastructure.repositories.delivery_repository import SqlAlchemyDeliveryRepository
from infrastructure.repositories.session_scope import session_scope

_PAYMENT_LOAD = (
    selectinload(PaymentModel.delivery).selectinload(DeliveryModel.address),
    selectinload(PaymentModel.delivery).selectinload(DeliveryModel.customer),
    selectinload(PaymentModel.delivery).selectinload(DeliveryModel.driver),
)


class SqlAlchemyPaymentRepository:
    def __init__(self, session_factory=SessionLocal, session=None):
        self._session_factory = session_factory
        self._session = session

    def get_by_id(self, payment_id: int) -> Optional[Payment]:
        with session_scope(self) as session:
            row = session.scalars(
                select(PaymentModel)
                .where(PaymentModel.id == payment_id)
                .options(*_PAYMENT_LOAD)
            ).one_or_none()
            if row is None:
                return None
            return self._to_payment(row)

    def save(self, payment: Payment) -> Payment:
        with session_scope(self, commit=True) as session:
            row = self._upsert(session, payment.id)
            self._apply_payment(row, payment)
            session.flush()
            session.refresh(row)
            return self._to_payment(row)

    def get_by_delivery(self, delivery_id: int) -> List[Payment]:
        with session_scope(self) as session:
            rows = session.scalars(
                select(PaymentModel)
                .where(PaymentModel.delivery_id == delivery_id)
                .options(*_PAYMENT_LOAD)
            ).all()
            return [self._to_payment(row) for row in rows]

    def list_all(self) -> List[Payment]:
        with session_scope(self) as session:
            rows = session.scalars(
                select(PaymentModel).order_by(PaymentModel.id).options(*_PAYMENT_LOAD)
            ).all()
            return [self._to_payment(row) for row in rows]

    def count(self, status: Optional[str] = None) -> int:
        with session_scope(self) as session:
            query = select(func.count()).select_from(PaymentModel)
            if status:
                query = query.where(PaymentModel.status == status)
            total = session.scalar(query)
            return total or 0

    def sum_amount(self, status: Optional[str] = None) -> int:
        with session_scope(self) as session:
            query = select(func.coalesce(func.sum(PaymentModel.amount), 0))
            if status:
                query = query.where(PaymentModel.status == status)
            total = session.scalar(query)
            return int(total or 0)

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
            refunded=row.refunded,
        )

    @staticmethod
    def _apply_payment(row: PaymentModel, payment: Payment) -> None:
        row.delivery_id = payment.delivery.id
        row.method = payment.method
        row.amount = payment.amount
        row.status = payment.status
        row.paid_at = payment.paid_at
        row.currency = payment.currency
        row.refunded = payment.refunded

    @staticmethod
    def _upsert(session: Session, entity_id: Optional[int]) -> PaymentModel:
        if entity_id is None:
            row = PaymentModel()
            session.add(row)
            return row
        row = session.get(PaymentModel, entity_id)
        if row is None:
            row = PaymentModel(id=entity_id)
            session.add(row)
        return row
