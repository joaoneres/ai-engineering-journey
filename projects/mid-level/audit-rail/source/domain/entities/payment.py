from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from domain.entities.delivery import Delivery
from domain.enums.payment_status import PaymentStatus


@dataclass
class Payment:
    id: Optional[int]
    delivery: Delivery
    method: str
    amount: int
    status: PaymentStatus
    paid_at: Optional[datetime] = None
    currency: str = "BRL"
    refunded: bool = False
