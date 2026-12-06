from __future__ import annotations

from datetime import datetime
from typing import List

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Identity, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from domain.enums.delivery_payment_status import DeliveryPaymentStatus

from .base import Base


class Delivery(Base):
    __tablename__ = "deliveries"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    address_id: Mapped[int] = mapped_column(ForeignKey("addresses.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False, index=True)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="BRL")
    date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    payment_status: Mapped[DeliveryPaymentStatus] = mapped_column(
        Enum(
            DeliveryPaymentStatus,
            native_enum=False,
            length=50,
            values_callable=lambda items: [item.value for item in items],
        ),
        nullable=False,
        index=True,
    )

    address: Mapped[Address] = relationship(back_populates="deliveries")
    customer: Mapped[Customer] = relationship(back_populates="deliveries")
    driver: Mapped[Driver] = relationship(back_populates="deliveries")
    occurrences: Mapped[List["Occurrence"]] = relationship(back_populates="delivery")
    payments: Mapped[List["Payment"]] = relationship(back_populates="delivery")
