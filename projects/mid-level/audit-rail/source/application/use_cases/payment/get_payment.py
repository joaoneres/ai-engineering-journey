from typing import Optional

from domain.entities.payment import Payment
from domain.unit_of_work import UnitOfWork


class GetPaymentUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, payment_id: int) -> Optional[Payment]:
        with self._unit_of_work as unit_of_work:
            return unit_of_work.payments.get_by_id(payment_id)
