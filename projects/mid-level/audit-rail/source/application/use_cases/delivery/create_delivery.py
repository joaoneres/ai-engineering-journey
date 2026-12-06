from datetime import datetime

from application.use_cases.audit.record_audit_event import record_audit_event
from domain.entities.delivery import Delivery
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.parse_enum import parse_enum
from domain.unit_of_work import UnitOfWork


class CreateDeliveryUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        delivery_id: int,
        address_id: int,
        customer_id: int,
        driver_id: int,
        price: int,
        payment_status,
        date: datetime,
        currency: str = "BRL",
    ) -> Delivery:
        with self._unit_of_work as unit_of_work:
            address = unit_of_work.addresses.get_by_id(address_id)
            customer = unit_of_work.customers.get_by_id(customer_id)
            driver = unit_of_work.drivers.get_by_id(driver_id)
            if address is None or customer is None or driver is None:
                raise ValueError("address, customer, and driver must exist")
            payment_status = parse_enum(DeliveryPaymentStatus, payment_status)
            delivery = Delivery(
                id=delivery_id,
                address=address,
                customer=customer,
                driver=driver,
                price=price,
                payment_status=payment_status,
                date=date,
                currency=currency,
            )
            saved = unit_of_work.deliveries.save(delivery)
            unit_of_work.commit()
            record_audit_event(
                unit_of_work,
                "create_delivery",
                "delivery",
                None,
                {
                    "id": saved.id,
                    "payment_status": saved.payment_status,
                    "price": saved.price,
                    "date": saved.date,
                    "currency": saved.currency,
                },
            )
            return saved
