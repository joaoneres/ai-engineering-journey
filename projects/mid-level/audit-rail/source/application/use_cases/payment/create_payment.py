from datetime import datetime
from typing import Optional

from domain.entities.payment import Payment
from domain.unit_of_work import UnitOfWork


class CreatePaymentUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        payment_id: int,
        delivery_id: int,
        method: str,
        amount: int,
        status: str,
        paid_at: Optional[datetime] = None,
        currency: str = "BRL",
    ) -> Payment:
        with self._unit_of_work as unit_of_work:
            delivery = unit_of_work.deliveries.get_by_id(delivery_id)
            if delivery is None:
                raise ValueError("delivery must exist")
            payment = Payment(
                id=payment_id,
                delivery=delivery,
                method=method,
                amount=amount,
                status=status,
                paid_at=paid_at,
                currency=currency,
            )
            saved = unit_of_work.payments.save(payment)
            unit_of_work.commit()
            return saved
