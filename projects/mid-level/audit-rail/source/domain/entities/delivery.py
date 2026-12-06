from dataclasses import dataclass
from datetime import datetime

from domain.entities.address import Address
from domain.entities.customer import Customer
from domain.entities.driver import Driver


@dataclass
class Delivery:
    id: int
    address: Address
    customer: Customer
    driver: Driver
    price: int
    payment_status: str
    date: datetime
    currency: str = "BRL"
