from datetime import datetime

from application.use_cases.audit.record_audit_event import record_audit_event
from domain.entities.occurrence import Occurrence
from domain.enums.occurrence_status import OccurrenceStatus
from domain.enums.occurrence_type import OccurrenceType
from domain.enums.parse_enum import parse_enum
from domain.unit_of_work import UnitOfWork


class CreateOccurrenceUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        occurrence_id: int,
        delivery_id: int,
        driver_id: int,
        occurrence_type,
        description: str,
        date: datetime,
        status,
    ) -> Occurrence:
        with self._unit_of_work as unit_of_work:
            delivery = unit_of_work.deliveries.get_by_id(delivery_id)
            driver = unit_of_work.drivers.get_by_id(driver_id)
            if delivery is None or driver is None:
                raise ValueError("delivery and driver must exist")
            occurrence_type = parse_enum(OccurrenceType, occurrence_type)
            status = parse_enum(OccurrenceStatus, status)
            occurrence = Occurrence(
                id=occurrence_id,
                delivery=delivery,
                driver=driver,
                type=occurrence_type,
                description=description,
                date=date,
                status=status,
            )
            saved = unit_of_work.occurrences.save(occurrence)
            unit_of_work.commit()
            record_audit_event(
                unit_of_work,
                "create_occurrence",
                "occurrence",
                None,
                {
                    "id": saved.id,
                    "delivery_id": saved.delivery.id,
                    "type": saved.type,
                    "status": saved.status,
                },
            )
            return saved
