def require_payment_sum(delivery, payments):
    total = sum(payment.amount for payment in payments)
    if total != delivery.price:
        raise ValueError(
            "Payment sum {total} for delivery {delivery_id} must equal price {price}.".format(
                total=total,
                delivery_id=delivery.id,
                price=delivery.price,
            )
        )
