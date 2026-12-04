from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from domain.entities.delivery import Delivery
from infrastructure.database.connection import SessionLocal
from infrastructure.models.delivery import Delivery as DeliveryModel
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

    @staticmethod
    def _to_delivery(row: DeliveryModel) -> Delivery:
        return Delivery(
            id=row.id,
            address=SqlAlchemyAddressRepository._to_address(row.address),
            customer=SqlAlchemyCustomerRepository._to_customer(row.customer),
            driver=SqlAlchemyDriverRepository._to_driver(row.driver),
            price=row.price,
            payment_status=row.payment_status,
            currency=row.currency,
        )

    @staticmethod
    def _apply_delivery(row: DeliveryModel, delivery: Delivery) -> None:
        row.address_id = delivery.address.id
        row.customer_id = delivery.customer.id
        row.driver_id = delivery.driver.id
        row.price = delivery.price
        row.payment_status = delivery.payment_status
        row.currency = delivery.currency

    @staticmethod
    def _upsert(session: Session, entity_id: int) -> DeliveryModel:
        row = session.get(DeliveryModel, entity_id)
        if row is None:
            row = DeliveryModel(id=entity_id)
            session.add(row)
        return row
