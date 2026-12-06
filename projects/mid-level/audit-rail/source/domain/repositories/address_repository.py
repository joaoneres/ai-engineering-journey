from typing import List, Optional, Protocol

from domain.entities.address import Address


class AddressRepository(Protocol):
    def get_by_id(self, address_id: int) -> Optional[Address]:
        ...

    def list_all(self) -> List[Address]:
        ...

    def save(self, address: Address) -> Address:
        ...

    def find_by_zip_country_number(
        self, zip_code: str, country: str, number: int
    ) -> Optional[Address]:
        ...
