from datetime import datetime

from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.summary.cached_summary import invalidate_cached_summary
from application.use_cases.guards import require_datetime
from application.use_cases.guards import require_id
from domain.entities.delivery import Delivery
from domain.exceptions.not_found import NotFound
from domain.enums.currency import Currency
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.parse_enum import parse_enum
from domain.unit_of_work import UnitOfWork


class CreateDeliveryUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        address_id: int,
        customer_id: int,
        driver_id: int,
        price: int,
        date: datetime,
        currency: str = "BRL",
    ) -> Delivery:
        require_id(address_id, "Address id")
        require_id(customer_id, "Customer id")
        require_id(driver_id, "Driver id")
        require_id(price, "Price")
        date = require_datetime(date, "Date")
        currency = parse_enum(Currency, currency or Currency.BRL).value
        with self._unit_of_work as unit_of_work:
            address = unit_of_work.addresses.get_by_id(address_id)
            customer = unit_of_work.customers.get_by_id(customer_id)
            driver = unit_of_work.drivers.get_by_id(driver_id)
            if address is None or customer is None or driver is None:
                raise NotFound("Address, customer, and driver must exist.")
            delivery = Delivery(
                id=None,
                address=address,
                customer=customer,
                driver=driver,
                price=price,
                payment_status=DeliveryPaymentStatus.PENDING,
                date=date,
                currency=currency,
            )
            saved = unit_of_work.deliveries.save(delivery)
            unit_of_work.commit()
            invalidate_cached_summary(unit_of_work)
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
