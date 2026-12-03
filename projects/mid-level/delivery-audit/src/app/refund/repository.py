from uuid import UUID

from app.refund.errors import RefundInvalid
from app.refund.model import Refund


class RefundRepository:
    def __init__(self, session) -> None:
        self.session = session

    def get(self, refund_id: UUID) -> Refund:
        row = self.session.get(Refund, refund_id)
        if row is None:
            raise RefundInvalid("refund not found")
        return row

    def add(self, refund: Refund) -> None:
        self.session.add(refund)
