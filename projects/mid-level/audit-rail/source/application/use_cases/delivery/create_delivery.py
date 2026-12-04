from domain.entities.delivery import Delivery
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
        payment_status: str,
        currency: str = "BRL",
    ) -> Delivery:
        with self._unit_of_work as unit_of_work:
            address = unit_of_work.addresses.get_by_id(address_id)
            customer = unit_of_work.customers.get_by_id(customer_id)
            driver = unit_of_work.drivers.get_by_id(driver_id)
            if address is None or customer is None or driver is None:
                raise ValueError("address, customer, and driver must exist")
            delivery = Delivery(
                id=delivery_id,
                address=address,
                customer=customer,
                driver=driver,
                price=price,
                payment_status=payment_status,
                currency=currency,
            )
            saved = unit_of_work.deliveries.save(delivery)
            unit_of_work.commit()
            return saved
