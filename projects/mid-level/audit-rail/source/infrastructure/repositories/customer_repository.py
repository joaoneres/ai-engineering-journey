from typing import Optional

from sqlalchemy.orm import Session

from domain.entities.customer import Customer
from infrastructure.database.connection import SessionLocal
from infrastructure.models.customer import Customer as CustomerModel


class SqlAlchemyCustomerRepository:
    def __init__(self, session_factory=SessionLocal):
        self._session_factory = session_factory

    def get_by_id(self, customer_id: int) -> Optional[Customer]:
        session = self._session_factory()
        try:
            row = session.get(CustomerModel, customer_id)
            if row is None:
                return None
            return self._to_customer(row)
        finally:
            session.close()

    def save(self, customer: Customer) -> Customer:
        session = self._session_factory()
        try:
            row = self._upsert(session, customer.id)
            self._apply_customer(row, customer)
            session.commit()
            return self._to_customer(row)
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @staticmethod
    def _to_customer(row: CustomerModel) -> Customer:
        return Customer(
            id=row.id,
            full_name=row.full_name,
            email=row.email,
            phone=row.phone,
            age=row.age,
            document=row.document,
        )

    @staticmethod
    def _apply_customer(row: CustomerModel, customer: Customer) -> None:
        row.full_name = customer.full_name
        row.email = customer.email
        row.phone = customer.phone
        row.age = customer.age
        row.document = customer.document

    @staticmethod
    def _upsert(session: Session, entity_id: int) -> CustomerModel:
        row = session.get(CustomerModel, entity_id)
        if row is None:
            row = CustomerModel(id=entity_id)
            session.add(row)
        return row
