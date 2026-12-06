from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from domain.entities.customer import Customer
from infrastructure.database.postgres import SessionLocal
from infrastructure.models.customer import Customer as CustomerModel
from infrastructure.repositories.session_scope import session_scope


class SqlAlchemyCustomerRepository:
    def __init__(self, session_factory=SessionLocal, session=None):
        self._session_factory = session_factory
        self._session = session

    def get_by_id(self, customer_id: int) -> Optional[Customer]:
        with session_scope(self) as session:
            row = session.get(CustomerModel, customer_id)
            if row is None:
                return None
            return self._to_customer(row)

    def list_all(self) -> List[Customer]:
        with session_scope(self) as session:
            rows = session.scalars(
                select(CustomerModel).order_by(CustomerModel.id)
            ).all()
            return [self._to_customer(row) for row in rows]

    def save(self, customer: Customer) -> Customer:
        with session_scope(self, commit=True) as session:
            row = self._upsert(session, customer.id)
            self._apply_customer(row, customer)
            session.flush()
            session.refresh(row)
            return self._to_customer(row)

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
    def _upsert(session: Session, entity_id: Optional[int]) -> CustomerModel:
        if entity_id is None:
            row = CustomerModel()
            session.add(row)
            return row
        row = session.get(CustomerModel, entity_id)
        if row is None:
            row = CustomerModel(id=entity_id)
            session.add(row)
        return row
