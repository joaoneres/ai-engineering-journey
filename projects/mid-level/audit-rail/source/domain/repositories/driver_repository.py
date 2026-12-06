from typing import List, Optional, Protocol

from domain.entities.driver import Driver


class DriverRepository(Protocol):
    def get_by_id(self, driver_id: int) -> Optional[Driver]:
        ...

    def list_all(self) -> List[Driver]:
        ...

    def save(self, driver: Driver) -> Driver:
        ...
