from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from domain.entities.address import Address
from infrastructure.database.postgres import SessionLocal
from infrastructure.models.address import Address as AddressModel
from infrastructure.repositories.session_scope import session_scope


class SqlAlchemyAddressRepository:
    def __init__(self, session_factory=SessionLocal, session=None):
        self._session_factory = session_factory
        self._session = session

    def get_by_id(self, address_id: int) -> Optional[Address]:
        with session_scope(self) as session:
            row = session.get(AddressModel, address_id)
            if row is None:
                return None
            return self._to_address(row)

    def list_all(self) -> List[Address]:
        with session_scope(self) as session:
            rows = session.scalars(
                select(AddressModel).order_by(AddressModel.id)
            ).all()
            return [self._to_address(row) for row in rows]

    def save(self, address: Address) -> Address:
        with session_scope(self, commit=True) as session:
            row = self._upsert(session, address.id)
            self._apply_address(row, address)
            session.flush()
            session.refresh(row)
            return self._to_address(row)

    def find_by_zip_country_number(
        self, zip_code: str, country: str, number: int
    ) -> Optional[Address]:
        with session_scope(self) as session:
            row = session.scalars(
                select(AddressModel).where(
                    AddressModel.zip == zip_code,
                    AddressModel.country == country,
                    AddressModel.number == number,
                )
            ).one_or_none()
            if row is None:
                return None
            return self._to_address(row)

    @staticmethod
    def _to_address(row: AddressModel) -> Address:
        return Address(
            id=row.id,
            street=row.street,
            number=row.number,
            complement=row.complement,
            neighborhood=row.neighborhood,
            city=row.city,
            state=row.state,
            zip=row.zip,
            country=row.country,
        )

    @staticmethod
    def _apply_address(row: AddressModel, address: Address) -> None:
        row.street = address.street
        row.number = address.number
        row.complement = address.complement
        row.neighborhood = address.neighborhood
        row.city = address.city
        row.state = address.state
        row.zip = address.zip
        row.country = address.country

    @staticmethod
    def _upsert(session: Session, entity_id: Optional[int]) -> AddressModel:
        if entity_id is None:
            row = AddressModel()
            session.add(row)
            return row
        row = session.get(AddressModel, entity_id)
        if row is None:
            row = AddressModel(id=entity_id)
            session.add(row)
        return row
