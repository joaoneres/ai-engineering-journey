from domain.entities.driver import Driver
from domain.unit_of_work import UnitOfWork


class CreateDriverUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        driver_id: int,
        full_name: str,
        phone: str,
        document: str,
    ) -> Driver:
        with self._unit_of_work as unit_of_work:
            driver = Driver(
                id=driver_id,
                full_name=full_name,
                phone=phone,
                document=document,
            )
            saved = unit_of_work.drivers.save(driver)
            unit_of_work.commit()
            return saved
