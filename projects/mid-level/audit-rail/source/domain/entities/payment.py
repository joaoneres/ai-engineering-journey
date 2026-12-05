from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from domain.entities.delivery import Delivery


@dataclass
class Payment:
    id: int
    delivery: Delivery
    method: str
    amount: int
    status: str
    paid_at: Optional[datetime] = None
    currency: str = "BRL"
    refunded: bool = False
