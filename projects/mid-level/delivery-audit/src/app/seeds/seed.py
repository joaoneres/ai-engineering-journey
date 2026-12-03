"""Deterministic seed. Enough rows for joins, filters, and a second page."""

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid5

from sqlalchemy import delete

from app.delivery.model import Customer, Delivery, Driver, Incident
from app.delivery.repository import DeliveryRepository
from app.refund.factory import RefundFactory
from app.refund.model import Refund

NAMESPACE = UUID("11111111-1111-4111-8111-111111111111")
CUSTOMERS = ("Ana", "Bruno", "Caio", "Duda")
DRIVERS = ("Eva", "Fabio", "Guto", "Helo")
STATUSES = ("delayed", "delivered", "damaged", "incomplete")


def uid(name: str) -> UUID:
    return uuid5(NAMESPACE, name)


def load_seed(session) -> list[UUID]:
    session.execute(delete(Refund))
    session.execute(delete(Incident))
    session.execute(delete(Delivery))
    session.execute(delete(Driver))
    session.execute(delete(Customer))

    customers = [Customer(id=uid(f"customer-{name}"), name=name) for name in CUSTOMERS]
    drivers = [Driver(id=uid(f"driver-{name}"), name=name) for name in DRIVERS]
    session.add_all(customers + drivers)
    session.flush()

    factory = RefundFactory()
    pending: list[UUID] = []
    start = datetime(2026, 5, 1, tzinfo=timezone.utc)
    deliveries = []
    for index in range(15):
        status = STATUSES[index % len(STATUSES)]
        delivery = Delivery(
            id=uid(f"delivery-{index}"),
            customer_id=customers[index % len(customers)].id,
            driver_id=drivers[index % 3].id,
            status=status,
            occurred_at=start + timedelta(days=index),
        )
        deliveries.append(delivery)
    deliveries_repo = DeliveryRepository(session)
    for delivery in deliveries:
        deliveries_repo.add(delivery)
    session.flush()
    for index, delivery in enumerate(deliveries):
        if index % 2 == 0:
            session.add(
                Incident(
                    id=uid(f"incident-{index}"),
                    delivery_id=delivery.id,
                    kind=delivery.status,
                    note=f"{delivery.status} on delivery {index}",
                )
            )
        if delivery.status != "delivered" and index % 3 == 0:
            refund = factory.create(delivery.id, f"{delivery.status} refund")
            refund.id = uid(f"refund-{index}")
            session.add(refund)
            pending.append(refund.id)
    return pending
