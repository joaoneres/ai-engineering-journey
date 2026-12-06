from typing import List, Optional, Tuple

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from domain.entities.delivery import Delivery
from infrastructure.database.postgres import SessionLocal
from infrastructure.models.delivery import Delivery as DeliveryModel
from infrastructure.models.payment import Payment as PaymentModel
from infrastructure.repositories.address_repository import SqlAlchemyAddressRepository
from infrastructure.repositories.customer_repository import SqlAlchemyCustomerRepository
from infrastructure.repositories.driver_repository import SqlAlchemyDriverRepository
from infrastructure.repositories.session_scope import session_scope

_DELIVERY_LOAD = (
    selectinload(DeliveryModel.address),
    selectinload(DeliveryModel.customer),
    selectinload(DeliveryModel.driver),
)


class SqlAlchemyDeliveryRepository:
    def __init__(self, session_factory=SessionLocal, session=None):
        self._session_factory = session_factory
        self._session = session

    def get_by_id(self, delivery_id: int) -> Optional[Delivery]:
        with session_scope(self) as session:
            row = session.scalars(
                select(DeliveryModel)
                .where(DeliveryModel.id == delivery_id)
                .options(*_DELIVERY_LOAD)
            ).one_or_none()
            if row is None:
                return None
            return self._to_delivery(row)

    def save(self, delivery: Delivery) -> Delivery:
        with session_scope(self, commit=True) as session:
            row = self._upsert(session, delivery.id)
            self._apply_delivery(row, delivery)
            session.flush()
            session.refresh(row)
            return self._to_delivery(row)

    def get_by_customer(self, customer_id: int) -> List[Delivery]:
        with session_scope(self) as session:
            rows = session.scalars(
                select(DeliveryModel)
                .where(DeliveryModel.customer_id == customer_id)
                .options(*_DELIVERY_LOAD)
            ).all()
            return [self._to_delivery(row) for row in rows]

    def list_all(self) -> List[Delivery]:
        with session_scope(self) as session:
            rows = session.scalars(
                select(DeliveryModel).order_by(DeliveryModel.id).options(*_DELIVERY_LOAD)
            ).all()
            return [self._to_delivery(row) for row in rows]

    def count(self) -> int:
        with session_scope(self) as session:
            total = session.scalar(select(func.count()).select_from(DeliveryModel))
            return total or 0

    def find_paginated(
        self,
        page: int,
        size: int = 10,
        status: Optional[str] = None,
        period: Optional[tuple] = None,
        customer_id: Optional[int] = None,
        driver_id: Optional[int] = None,
        refunded: Optional[bool] = None,
    ) -> Tuple[List[Delivery], int]:
        with session_scope(self) as session:
            conditions = self._page_filters(
                status, period, customer_id, driver_id, refunded
            )
            count_query = select(func.count()).select_from(DeliveryModel)
            page_query = (
                select(DeliveryModel)
                .join(DeliveryModel.customer)
                .join(DeliveryModel.driver)
                .outerjoin(DeliveryModel.occurrences)
                .options(
                    contains_eager(DeliveryModel.customer),
                    contains_eager(DeliveryModel.driver),
                    selectinload(DeliveryModel.address),
                )
                .distinct()
                .order_by(DeliveryModel.id)
            )
            if conditions:
                count_query = count_query.where(*conditions)
                page_query = page_query.where(*conditions)
            total = session.scalar(count_query)
            offset = (page - 1) * size if page > 0 else 0
            rows = session.scalars(
                page_query.offset(offset).limit(size)
            ).unique().all()
            return [self._to_delivery(row) for row in rows], total or 0

    @staticmethod
    def _page_filters(status, period, customer_id, driver_id, refunded):
        conditions = []
        if status:
            conditions.append(DeliveryModel.payment_status == status)
        if customer_id is not None:
            conditions.append(DeliveryModel.customer_id == customer_id)
        if driver_id is not None:
            conditions.append(DeliveryModel.driver_id == driver_id)
        if refunded is not None:
            refunded_payment = exists().where(
                PaymentModel.delivery_id == DeliveryModel.id,
                PaymentModel.refunded.is_(True),
            )
            conditions.append(refunded_payment if refunded else ~refunded_payment)
        start, end = (None, None)
        if period:
            start, end = period
        if start is not None:
            conditions.append(DeliveryModel.date >= start)
        if end is not None:
            conditions.append(DeliveryModel.date <= end)
        return conditions

    @staticmethod
    def _to_delivery(row: DeliveryModel) -> Delivery:
        return Delivery(
            id=row.id,
            address=SqlAlchemyAddressRepository._to_address(row.address),
            customer=SqlAlchemyCustomerRepository._to_customer(row.customer),
            driver=SqlAlchemyDriverRepository._to_driver(row.driver),
            price=row.price,
            payment_status=row.payment_status,
            date=row.date,
            currency=row.currency,
        )

    @staticmethod
    def _apply_delivery(row: DeliveryModel, delivery: Delivery) -> None:
        row.address_id = delivery.address.id
        row.customer_id = delivery.customer.id
        row.driver_id = delivery.driver.id
        row.price = delivery.price
        row.payment_status = delivery.payment_status
        row.date = delivery.date
        row.currency = delivery.currency

    @staticmethod
    def _upsert(session: Session, entity_id: Optional[int]) -> DeliveryModel:
        if entity_id is None:
            row = DeliveryModel()
            session.add(row)
            return row
        row = session.get(DeliveryModel, entity_id)
        if row is None:
            row = DeliveryModel(id=entity_id)
            session.add(row)
        return row
