from domain.entities.payment import Payment
from domain.unit_of_work import UnitOfWork


class ApproveRefundUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, payment_id: int) -> Payment:
        if isinstance(payment_id, bool) or not isinstance(payment_id, int) or payment_id < 1:
            raise ValueError("Payment id must be a positive integer.")
        with self._unit_of_work as unit_of_work:
            payment = unit_of_work.payments.get_by_id(payment_id)
            if payment is None:
                raise ValueError("Payment was not found.")
            payment.status = "refunded"
            payment.refunded = True
            payment.delivery.payment_status = "cancelled"
            unit_of_work.payments.save(payment)
            unit_of_work.deliveries.save(payment.delivery)
            unit_of_work.commit()
            return payment
