from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_id
from domain.entities.payment import Payment
from domain.exceptions.not_found import NotFound
from domain.unit_of_work import UnitOfWork


class GetPaymentUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, payment_id: int) -> Payment:
        require_id(payment_id, "Payment id")
        with self._unit_of_work as unit_of_work:
            payment = unit_of_work.payments.get_by_id(payment_id)
            record_audit_event(
                unit_of_work,
                "get_payment",
                "payment",
                None,
                None if payment is None else {"id": payment.id, "status": payment.status},
            )
            if payment is None:
                raise NotFound("Payment was not found.")
            return payment
