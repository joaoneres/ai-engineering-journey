from typing import List, Optional, Protocol

from domain.entities.customer import Customer


class CustomerRepository(Protocol):
    def get_by_id(self, customer_id: int) -> Optional[Customer]:
        ...

    def list_all(self) -> List[Customer]:
        ...

    def save(self, customer: Customer) -> Customer:
        ...
