from datetime import datetime

from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_datetime
from application.use_cases.guards import require_id
from application.use_cases.guards import require_text
from domain.entities.occurrence import Occurrence
from domain.exceptions.business_rule_error import BusinessRuleError
from domain.exceptions.not_found import NotFound
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.occurrence_status import OccurrenceStatus
from domain.enums.occurrence_type import OccurrenceType
from domain.enums.parse_enum import parse_enum
from domain.unit_of_work import UnitOfWork


class CreateOccurrenceUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        delivery_id: int,
        driver_id: int,
        occurrence_type,
        description: str,
        date: datetime,
    ) -> Occurrence:
        require_id(delivery_id, "Delivery id")
        require_id(driver_id, "Driver id")
        description = require_text(description, "Description")
        date = require_datetime(date, "Date")
        occurrence_type = parse_enum(OccurrenceType, occurrence_type)
        with self._unit_of_work as unit_of_work:
            delivery = unit_of_work.deliveries.get_by_id(delivery_id)
            driver = unit_of_work.drivers.get_by_id(driver_id)
            if delivery is None or driver is None:
                raise NotFound("Delivery and driver must exist.")
            if delivery.payment_status is DeliveryPaymentStatus.CANCELLED:
                raise BusinessRuleError(
                    "An occurrence cannot be opened for a cancelled delivery."
                )
            status = OccurrenceStatus.OPEN
            occurrence = Occurrence(
                id=None,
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
