from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from domain.entities.address import Address
from infrastructure.database.connection import SessionLocal
from infrastructure.models.address import Address as AddressModel


class SqlAlchemyAddressRepository:
    def __init__(self, session_factory=SessionLocal):
        self._session_factory = session_factory

    def get_by_id(self, address_id: int) -> Optional[Address]:
        session = self._session_factory()
        try:
            row = session.get(AddressModel, address_id)
            if row is None:
                return None
            return self._to_address(row)
        finally:
            session.close()

    def save(self, address: Address) -> Address:
        session = self._session_factory()
        try:
            row = self._upsert(session, address.id)
            self._apply_address(row, address)
            session.commit()
            return self._to_address(row)
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def find_by_zip_country_number(
        self, zip_code: str, country: str, number: int
    ) -> Optional[Address]:
        session = self._session_factory()
        try:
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
        finally:
            session.close()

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
    def _upsert(session: Session, entity_id: int) -> AddressModel:
        row = session.get(AddressModel, entity_id)
        if row is None:
            row = AddressModel(id=entity_id)
            session.add(row)
        return row
