from __future__ import annotations

from typing import List

from sqlalchemy import BigInteger, Identity, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    document: Mapped[str] = mapped_column(String(50), nullable=False)

    deliveries: Mapped[List["Delivery"]] = relationship(back_populates="driver")
    occurrences: Mapped[List["Occurrence"]] = relationship(back_populates="driver")
