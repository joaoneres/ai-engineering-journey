from typing import Optional, Protocol

from domain.entities.customer import Customer


class CustomerRepository(Protocol):
    def get_by_id(self, customer_id: int) -> Optional[Customer]:
        ...

    def save(self, customer: Customer) -> Customer:
        ...
