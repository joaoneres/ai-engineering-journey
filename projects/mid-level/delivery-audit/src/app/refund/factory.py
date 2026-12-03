from uuid import UUID, uuid4

from app.refund.errors import RefundInvalid
from app.refund.model import Refund


class RefundFactory:
    def create(self, delivery_id: UUID, reason: str) -> Refund:
        text = reason.strip()
        if not text:
            raise RefundInvalid("reason is required")
        return Refund(id=uuid4(), delivery_id=delivery_id, reason=text, status="pending")
