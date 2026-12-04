from dataclasses import dataclass
from datetime import datetime

from domain.delivery import Delivery
from domain.driver import Driver


@dataclass
class Occurrence:
    id: int
    delivery: Delivery
    driver: Driver
    type: str
    description: str
    date: datetime
    status: str
