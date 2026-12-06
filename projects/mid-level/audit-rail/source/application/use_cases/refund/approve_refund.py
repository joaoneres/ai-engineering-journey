from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.summary.cached_summary import invalidate_cached_summary
from application.use_cases.guards import require_id
from application.use_cases.payment.require_payment_sum import require_exact_sum
from domain.entities.payment import Payment
from domain.exceptions.business_rule_error import BusinessRuleError
from domain.exceptions.not_found import NotFound
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.payment_status import PaymentStatus
from domain.unit_of_work import UnitOfWork


class ApproveRefundUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, payment_id: int) -> Payment:
        require_id(payment_id, "Payment id")
        with self._unit_of_work as unit_of_work:
            payment = unit_of_work.payments.get_by_id(payment_id)
            if payment is None:
                raise NotFound("Payment was not found.")
            if payment.refunded or payment.status is PaymentStatus.REFUNDED:
                raise BusinessRuleError("This payment is already refunded.")
            if payment.status is not PaymentStatus.PAID:
                raise BusinessRuleError("Only a paid payment can be refunded.")
            delivery = payment.delivery
            if delivery.payment_status is DeliveryPaymentStatus.CANCELLED:
                raise BusinessRuleError("This delivery is already cancelled.")
            payments = unit_of_work.payments.get_by_delivery(delivery.id)
            if not payments:
                payments = [payment]
            require_exact_sum(delivery, payments)
            previous = {
                "delivery_id": delivery.id,
                "delivery_status": delivery.payment_status,
                "payments": [
                    {"id": item.id, "status": item.status, "refunded": item.refunded}
                    for item in payments
                ],
            }
            delivery.payment_status = DeliveryPaymentStatus.CANCELLED
            unit_of_work.deliveries.save(delivery)
            updated = payment
            for item in payments:
                if item.status is PaymentStatus.CANCELLED:
                    continue
                item.status = PaymentStatus.REFUNDED
                item.refunded = True
                saved = unit_of_work.payments.save(item)
                if saved.id == payment.id:
                    updated = saved
            unit_of_work.commit()
            invalidate_cached_summary(unit_of_work)
            record_audit_event(
                unit_of_work,
                "approve_refund",
                "delivery",
                previous,
                {
                    "delivery_id": delivery.id,
                    "delivery_status": delivery.payment_status,
                    "payments": [
                        {"id": item.id, "status": item.status, "refunded": item.refunded}
                        for item in payments
                    ],
                },
            )
            return updated
