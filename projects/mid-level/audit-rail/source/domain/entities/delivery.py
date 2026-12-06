from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from domain.entities.address import Address
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.entities.customer import Customer
from domain.entities.driver import Driver


@dataclass
class Delivery:
    id: Optional[int]
    address: Address
    customer: Customer
    driver: Driver
    price: int
    payment_status: DeliveryPaymentStatus
    date: datetime
    currency: str = "BRL"
