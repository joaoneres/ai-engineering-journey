from typing import List, Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from domain.entities.driver import Driver
from infrastructure.database.postgres import SessionLocal
from infrastructure.models.driver import Driver as DriverModel
from infrastructure.repositories.session_scope import session_scope


class SqlAlchemyDriverRepository:
    def __init__(self, session_factory=SessionLocal, session=None):
        self._session_factory = session_factory
        self._session = session

    def get_by_id(self, driver_id: int) -> Optional[Driver]:
        with session_scope(self) as session:
            row = session.get(DriverModel, driver_id)
            if row is None:
                return None
            return self._to_driver(row)

    def list_all(self) -> List[Driver]:
        with session_scope(self) as session:
            driver_ids = session.execute(
                text(
                    "SELECT DISTINCT drivers.id "
                    "FROM deliveries "
                    "RIGHT JOIN drivers ON drivers.id = deliveries.driver_id "
                    "ORDER BY drivers.id"
                )
            ).scalars().all()
            if not driver_ids:
                return []
            rows = session.scalars(
                select(DriverModel)
                .where(DriverModel.id.in_(driver_ids))
                .order_by(DriverModel.id)
            ).all()
            return [self._to_driver(row) for row in rows]

    def save(self, driver: Driver) -> Driver:
        with session_scope(self, commit=True) as session:
            row = self._upsert(session, driver.id)
            self._apply_driver(row, driver)
            session.flush()
            session.refresh(row)
            return self._to_driver(row)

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
    def _upsert(session: Session, entity_id: Optional[int]) -> DriverModel:
        if entity_id is None:
            row = DriverModel()
            session.add(row)
            return row
        row = session.get(DriverModel, entity_id)
        if row is None:
            row = DriverModel(id=entity_id)
            session.add(row)
        return row
