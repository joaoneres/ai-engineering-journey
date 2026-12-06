from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from domain.entities.occurrence import Occurrence
from infrastructure.database.postgres import SessionLocal
from infrastructure.models.delivery import Delivery as DeliveryModel
from infrastructure.models.occurrence import Occurrence as OccurrenceModel
from infrastructure.repositories.delivery_repository import SqlAlchemyDeliveryRepository
from infrastructure.repositories.driver_repository import SqlAlchemyDriverRepository
from infrastructure.repositories.session_scope import session_scope

_OCCURRENCE_LOAD = (
    selectinload(OccurrenceModel.delivery).selectinload(DeliveryModel.address),
    selectinload(OccurrenceModel.delivery).selectinload(DeliveryModel.customer),
    selectinload(OccurrenceModel.delivery).selectinload(DeliveryModel.driver),
    selectinload(OccurrenceModel.driver),
)


class SqlAlchemyOccurrenceRepository:
    def __init__(self, session_factory=SessionLocal, session=None):
        self._session_factory = session_factory
        self._session = session

    def get_by_id(self, occurrence_id: int) -> Optional[Occurrence]:
        with session_scope(self) as session:
            row = session.scalars(
                select(OccurrenceModel)
                .where(OccurrenceModel.id == occurrence_id)
                .options(*_OCCURRENCE_LOAD)
            ).one_or_none()
            if row is None:
                return None
            return self._to_occurrence(row)

    def save(self, occurrence: Occurrence) -> Occurrence:
        with session_scope(self, commit=True) as session:
            row = self._upsert(session, occurrence.id)
            self._apply_occurrence(row, occurrence)
            session.flush()
            session.refresh(row)
            return self._to_occurrence(row)

    def get_by_delivery(self, delivery_id: int) -> List[Occurrence]:
        with session_scope(self) as session:
            rows = session.scalars(
                select(OccurrenceModel)
                .where(OccurrenceModel.delivery_id == delivery_id)
                .options(*_OCCURRENCE_LOAD)
            ).all()
            return [self._to_occurrence(row) for row in rows]

    def list_all(self) -> List[Occurrence]:
        with session_scope(self) as session:
            rows = session.scalars(
                select(OccurrenceModel)
                .order_by(OccurrenceModel.id)
                .options(*_OCCURRENCE_LOAD)
            ).all()
            return [self._to_occurrence(row) for row in rows]

    @staticmethod
    def _to_occurrence(row: OccurrenceModel) -> Occurrence:
        return Occurrence(
            id=row.id,
            delivery=SqlAlchemyDeliveryRepository._to_delivery(row.delivery),
            driver=SqlAlchemyDriverRepository._to_driver(row.driver),
            type=row.type,
            description=row.description,
            date=row.date,
            status=row.status,
        )

    @staticmethod
    def _apply_occurrence(row: OccurrenceModel, occurrence: Occurrence) -> None:
        row.delivery_id = occurrence.delivery.id
        row.driver_id = occurrence.driver.id
        row.type = occurrence.type
        row.description = occurrence.description
        row.date = occurrence.date
        row.status = occurrence.status

    @staticmethod
    def _upsert(session: Session, entity_id: Optional[int]) -> OccurrenceModel:
        if entity_id is None:
            row = OccurrenceModel()
            session.add(row)
            return row
        row = session.get(OccurrenceModel, entity_id)
        if row is None:
            row = OccurrenceModel(id=entity_id)
            session.add(row)
        return row
