from datetime import datetime

from domain.entities.occurrence import Occurrence
from domain.unit_of_work import UnitOfWork


class CreateOccurrenceUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        occurrence_id: int,
        delivery_id: int,
        driver_id: int,
        occurrence_type: str,
        description: str,
        date: datetime,
        status: str,
    ) -> Occurrence:
        with self._unit_of_work as unit_of_work:
            delivery = unit_of_work.deliveries.get_by_id(delivery_id)
            driver = unit_of_work.drivers.get_by_id(driver_id)
            if delivery is None or driver is None:
                raise ValueError("delivery and driver must exist")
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
            return saved
