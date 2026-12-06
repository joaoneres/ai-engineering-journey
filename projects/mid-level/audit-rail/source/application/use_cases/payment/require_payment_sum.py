from domain.exceptions.business_rule_error import BusinessRuleError


def require_payment_sum(delivery, payments):
    total = sum(payment.amount for payment in payments)
    if total != delivery.price:
        raise BusinessRuleError(
            "Payment sum {total} for delivery {delivery_id} must equal price {price}.".format(
                total=total,
                delivery_id=delivery.id,
                price=delivery.price,
            )
        )
