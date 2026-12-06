from datetime import datetime

from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.summary.cached_summary import invalidate_cached_summary
from application.use_cases.guards import require_datetime
from application.use_cases.guards import require_id
from application.use_cases.payment.require_payment_sum import settle_delivery_status
from domain.entities.payment import Payment
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.payment_status import PaymentStatus
from domain.exceptions.business_rule_error import BusinessRuleError
from domain.exceptions.not_found import NotFound
from domain.unit_of_work import UnitOfWork


class MarkPaymentPaidUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, payment_id: int, paid_at: datetime) -> Payment:
        require_id(payment_id, "Payment id")
        paid_at = require_datetime(paid_at, "Paid at")
        with self._unit_of_work as unit_of_work:
            payment = unit_of_work.payments.get_by_id(payment_id)
            if payment is None:
                raise NotFound("Payment was not found.")
            if payment.status is not PaymentStatus.PENDING:
                raise BusinessRuleError("Only a pending payment can be marked as paid.")
            delivery = payment.delivery
            if delivery.payment_status is DeliveryPaymentStatus.CANCELLED:
                raise BusinessRuleError("A cancelled delivery cannot receive a payment.")
            payments = unit_of_work.payments.get_by_delivery(delivery.id)
            current = _same(payments, payment.id)
            current.status = PaymentStatus.PAID
            current.paid_at = paid_at
            settle_delivery_status(delivery, payments)
            unit_of_work.deliveries.save(delivery)
            saved = unit_of_work.payments.save(current)
            unit_of_work.commit()
            invalidate_cached_summary(unit_of_work)
            record_audit_event(
                unit_of_work,
                "mark_payment_paid",
                "payment",
                {"id": saved.id, "status": PaymentStatus.PENDING},
                {"id": saved.id, "status": saved.status, "paid_at": saved.paid_at},
            )
            return saved


def _same(payments, payment_id):
    for payment in payments:
        if payment.id == payment_id:
            return payment
    raise NotFound("Payment was not found.")
