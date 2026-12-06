from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.payment_status import PaymentStatus
from domain.exceptions.business_rule_error import BusinessRuleError


def counted_payments(payments):
    return [
        payment
        for payment in payments
        if payment.status is not PaymentStatus.CANCELLED
    ]


def counted_total(payments):
    return sum(payment.amount for payment in counted_payments(payments))


def require_not_over_price(delivery, payments):
    total = counted_total(payments)
    if total > delivery.price:
        raise BusinessRuleError(
            "Payment sum {total} for delivery {delivery_id} exceeds price {price}.".format(
                total=total,
                delivery_id=delivery.id,
                price=delivery.price,
            )
        )
    return total


def require_exact_sum(delivery, payments):
    total = counted_total(payments)
    if total != delivery.price:
        raise BusinessRuleError(
            "Payment sum {total} for delivery {delivery_id} must equal price {price}.".format(
                total=total,
                delivery_id=delivery.id,
                price=delivery.price,
            )
        )
    return total


def settle_delivery_status(delivery, payments):
    counted = counted_payments(payments)
    total = counted_total(payments)
    covered = (
        total == delivery.price
        and len(counted) > 0
        and all(payment.status is PaymentStatus.PAID for payment in counted)
    )
    if covered:
        delivery.payment_status = DeliveryPaymentStatus.PAID
        return
    if delivery.payment_status is DeliveryPaymentStatus.PAID:
        delivery.payment_status = DeliveryPaymentStatus.PENDING
