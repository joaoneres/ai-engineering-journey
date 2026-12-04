from dataclasses import dataclass

from domain.address import Address
from domain.customer import Customer
from domain.driver import Driver


@dataclass
class Delivery:
    id: int
    address: Address
    customer: Customer
    driver: Driver
    price: int
    payment_status: str
    currency: str = "BRL"
