from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from domain.entities.delivery import Delivery
from domain.enums.occurrence_status import OccurrenceStatus
from domain.enums.occurrence_type import OccurrenceType
from domain.entities.driver import Driver


@dataclass
class Occurrence:
    id: Optional[int]
    delivery: Delivery
    driver: Driver
    type: OccurrenceType
    description: str
    date: datetime
    status: OccurrenceStatus
