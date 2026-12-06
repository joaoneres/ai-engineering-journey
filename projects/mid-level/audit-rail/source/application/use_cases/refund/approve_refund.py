from domain.entities.payment import Payment
from domain.unit_of_work import UnitOfWork


class ApproveRefundUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, payment_id: int) -> Payment:
        with self._unit_of_work as unit_of_work:
            payment = unit_of_work.payments.get_by_id(payment_id)
            if payment is None:
                raise ValueError("payment must exist")
            payment.status = "refunded"
            payment.refunded = True
            payment.delivery.payment_status = "cancelled"
            unit_of_work.payments.save(payment)
            unit_of_work.deliveries.save(payment.delivery)
            unit_of_work.commit()
            return payment
