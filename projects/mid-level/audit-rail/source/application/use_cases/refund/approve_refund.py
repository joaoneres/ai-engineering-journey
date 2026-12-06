from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.payment.require_payment_sum import require_payment_sum
from domain.entities.payment import Payment
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.payment_status import PaymentStatus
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
            delivery = payment.delivery
            payments = unit_of_work.payments.get_by_delivery(delivery.id)
            if not payments:
                payments = [payment]
            require_payment_sum(delivery, payments)
            previous = {
                "delivery_id": delivery.id,
                "delivery_status": delivery.payment_status,
                "payments": [
                    {"id": item.id, "status": item.status, "refunded": item.refunded}
                    for item in payments
                ],
            }
            delivery.payment_status = DeliveryPaymentStatus.CANCELLED
            for item in payments:
                item.status = PaymentStatus.REFUNDED
                item.refunded = True
                unit_of_work.payments.save(item)
            unit_of_work.deliveries.save(delivery)
            unit_of_work.commit()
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
            return payment
