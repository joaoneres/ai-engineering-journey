from typing import Optional

from sqlalchemy.orm import Session

from domain.entities.driver import Driver
from infrastructure.database.connection import SessionLocal
from infrastructure.models.driver import Driver as DriverModel


class SqlAlchemyDriverRepository:
    def __init__(self, session_factory=SessionLocal):
        self._session_factory = session_factory

    def get_by_id(self, driver_id: int) -> Optional[Driver]:
        session = self._session_factory()
        try:
            row = session.get(DriverModel, driver_id)
            if row is None:
                return None
            return self._to_driver(row)
        finally:
            session.close()

    def save(self, driver: Driver) -> Driver:
        session = self._session_factory()
        try:
            row = self._upsert(session, driver.id)
            self._apply_driver(row, driver)
            session.commit()
            return self._to_driver(row)
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @staticmethod
    def _to_driver(row: DriverModel) -> Driver:
        return Driver(
            id=row.id,
            full_name=row.full_name,
            phone=row.phone,
            document=row.document,
        )

    @staticmethod
    def _apply_driver(row: DriverModel, driver: Driver) -> None:
        row.full_name = driver.full_name
        row.phone = driver.phone
        row.document = driver.document

    @staticmethod
    def _upsert(session: Session, entity_id: int) -> DriverModel:
        row = session.get(DriverModel, entity_id)
        if row is None:
            row = DriverModel(id=entity_id)
            session.add(row)
        return row
