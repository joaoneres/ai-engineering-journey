from datetime import datetime
from typing import Optional

from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_id
from application.use_cases.payment.require_payment_sum import require_payment_sum
from domain.entities.payment import Payment
from domain.exceptions.business_rule_error import BusinessRuleError
from domain.exceptions.not_found import NotFound
from domain.exceptions.validation_error import ValidationError
from domain.enums.currency import Currency
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.payment_method import PaymentMethod
from domain.enums.payment_status import PaymentStatus
from domain.enums.parse_enum import parse_enum
from domain.unit_of_work import UnitOfWork

_CREATABLE = (PaymentStatus.PENDING, PaymentStatus.PAID)


class CreatePaymentUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        delivery_id: int,
        method: str,
        amount: int,
        status,
        paid_at: Optional[datetime] = None,
        currency: str = "BRL",
    ) -> Payment:
        require_id(delivery_id, "Delivery id")
        method = parse_enum(PaymentMethod, method).value
        require_id(amount, "Amount")
        currency = parse_enum(Currency, currency or Currency.BRL).value
        status = parse_enum(PaymentStatus, status)
        if status not in _CREATABLE:
            raise BusinessRuleError("A payment can only be created as pending or paid.")
        if status is PaymentStatus.PAID and paid_at is None:
            raise ValidationError("A paid payment needs the date it was paid.")
        if status is PaymentStatus.PENDING and paid_at is not None:
            raise BusinessRuleError("A pending payment cannot have a paid date.")
        with self._unit_of_work as unit_of_work:
            delivery = unit_of_work.deliveries.get_by_id(delivery_id)
            if delivery is None:
                raise NotFound("Delivery was not found.")
            if delivery.payment_status is DeliveryPaymentStatus.CANCELLED:
                raise BusinessRuleError("A cancelled delivery cannot receive a payment.")
            payment = Payment(
                id=None,
                delivery=delivery,
                method=method,
                amount=amount,
                status=status,
                paid_at=paid_at,
                currency=currency,
            )
            existing = unit_of_work.payments.get_by_delivery(delivery.id)
            others = [item for item in existing if item.id != payment.id]
            payments = others + [payment]
            require_payment_sum(delivery, payments)
            if all(item.status is PaymentStatus.PAID for item in payments):
                delivery.payment_status = DeliveryPaymentStatus.PAID
            else:
                delivery.payment_status = DeliveryPaymentStatus.PENDING
            saved = unit_of_work.payments.save(payment)
            unit_of_work.deliveries.save(delivery)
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
