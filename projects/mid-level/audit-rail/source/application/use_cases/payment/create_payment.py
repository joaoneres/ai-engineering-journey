from datetime import datetime
from typing import Optional

from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.payment.require_payment_sum import require_payment_sum
from domain.entities.payment import Payment
from domain.enums.payment_status import PaymentStatus
from domain.enums.parse_enum import parse_enum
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
        status,
        paid_at: Optional[datetime] = None,
        currency: str = "BRL",
    ) -> Payment:
        with self._unit_of_work as unit_of_work:
            delivery = unit_of_work.deliveries.get_by_id(delivery_id)
            if delivery is None:
                raise ValueError("delivery must exist")
            status = parse_enum(PaymentStatus, status)
            payment = Payment(
                id=payment_id,
                delivery=delivery,
                method=method,
                amount=amount,
                status=status,
                paid_at=paid_at,
                currency=currency,
            )
            existing = unit_of_work.payments.get_by_delivery(delivery.id)
            others = [item for item in existing if item.id != payment.id]
            require_payment_sum(delivery, others + [payment])
            saved = unit_of_work.payments.save(payment)
            unit_of_work.commit()
            record_audit_event(
                unit_of_work,
                "create_payment",
                "payment",
                None,
                {
                    "id": saved.id,
                    "delivery_id": saved.delivery.id,
                    "method": saved.method,
                    "amount": saved.amount,
                    "status": saved.status,
                    "refunded": saved.refunded,
                },
            )
            return saved
