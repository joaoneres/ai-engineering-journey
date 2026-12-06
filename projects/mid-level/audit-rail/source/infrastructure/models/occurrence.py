from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Identity, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from domain.enums.occurrence_status import OccurrenceStatus
from domain.enums.occurrence_type import OccurrenceType

from .base import Base


class Occurrence(Base):
    __tablename__ = "occurrences"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    delivery_id: Mapped[int] = mapped_column(ForeignKey("deliveries.id"), nullable=False, index=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    type: Mapped[OccurrenceType] = mapped_column(
        Enum(
            OccurrenceType,
            native_enum=False,
            length=50,
            values_callable=lambda items: [item.value for item in items],
        ),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[OccurrenceStatus] = mapped_column(
        Enum(
            OccurrenceStatus,
            native_enum=False,
            length=50,
            values_callable=lambda items: [item.value for item in items],
        ),
        nullable=False,
    )

    delivery: Mapped[Delivery] = relationship(back_populates="occurrences")
    driver: Mapped[Driver] = relationship(back_populates="occurrences")
