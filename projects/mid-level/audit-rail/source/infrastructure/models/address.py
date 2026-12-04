from __future__ import annotations

from typing import List

from sqlalchemy import BigInteger, Identity, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Address(Base):
    __tablename__ = "addresses"
    __table_args__ = (UniqueConstraint("zip", "country", "number"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    street: Mapped[str] = mapped_column(String(255), nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    complement: Mapped[str] = mapped_column(String(255), nullable=False)
    neighborhood: Mapped[str] = mapped_column(String(100), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    zip: Mapped[str] = mapped_column(String(20), nullable=False)
    country: Mapped[str] = mapped_column(String(3), nullable=False)

    deliveries: Mapped[List["Delivery"]] = relationship(back_populates="address")
