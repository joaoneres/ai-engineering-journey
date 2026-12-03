import uuid

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.refund.errors import RefundInvalid
from app.shared.db import Base


class Refund(Base):
    __tablename__ = "refunds"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    delivery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deliveries.id"))
    reason: Mapped[str] = mapped_column(String(240))
    status: Mapped[str] = mapped_column(String(32))

    def approve(self) -> None:
        if self.status != "pending":
            raise RefundInvalid("only a pending refund can be approved")
        self.status = "approved"
