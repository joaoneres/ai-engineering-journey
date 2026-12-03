"""Join reports and the paginated delivery list.

INNER JOIN keeps a delivery only when customer and driver exist.
LEFT JOIN keeps a delivery when it has no incident.
RIGHT JOIN keeps a driver when they have no delivery.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import exists, func, select

from app.delivery.model import Customer, Delivery, Driver
from app.delivery.repository import DeliveryRepository
from app.refund.errors import DomainError
from app.refund.model import Refund
from app.shared.cache import RedisCache

INNER_SQL = """
SELECT d.id AS delivery_id, c.name AS customer, r.name AS driver, d.status
FROM deliveries AS d
INNER JOIN customers AS c ON c.id = d.customer_id
INNER JOIN drivers AS r ON r.id = d.driver_id
ORDER BY d.occurred_at
"""

LEFT_SQL = """
SELECT d.id AS delivery_id, c.name AS customer, i.kind AS incident
FROM deliveries AS d
INNER JOIN customers AS c ON c.id = d.customer_id
LEFT JOIN incidents AS i ON i.delivery_id = d.id
ORDER BY d.occurred_at
"""

RIGHT_SQL = """
SELECT r.name AS driver, d.id AS delivery_id, d.status
FROM deliveries AS d
RIGHT JOIN drivers AS r ON r.id = d.driver_id
ORDER BY r.name
"""

JOIN_SQL = {"inner": INNER_SQL, "left": LEFT_SQL, "right": RIGHT_SQL}


def run_join(deliveries: DeliveryRepository, kind: str) -> list[dict]:
    sql = JOIN_SQL.get(kind)
    if sql is None:
        raise DomainError("join must be inner, left, or right")
    return deliveries.fetch_sql(sql)


def _filtered(status, customer_id, driver_id, start, end, has_refund):
    statement = (
        select(Delivery, Customer.name, Driver.name)
        .join(Customer, Delivery.customer_id == Customer.id)
        .join(Driver, Delivery.driver_id == Driver.id)
    )
    if status:
        statement = statement.where(Delivery.status == status)
    if customer_id:
        statement = statement.where(Delivery.customer_id == customer_id)
    if driver_id:
        statement = statement.where(Delivery.driver_id == driver_id)
    if start:
        statement = statement.where(Delivery.occurred_at >= start)
    if end:
        statement = statement.where(Delivery.occurred_at < end)
    refund_exists = exists(select(Refund.id).where(Refund.delivery_id == Delivery.id))
    if has_refund is True:
        statement = statement.where(refund_exists)
    elif has_refund is False:
        statement = statement.where(~refund_exists)
    return statement


def _dump(delivery: Delivery, customer: str, driver: str) -> dict:
    return {
        "id": str(delivery.id),
        "customer": customer,
        "driver": driver,
        "status": delivery.status,
        "occurred_at": delivery.occurred_at.isoformat(),
        "refunded_at": delivery.refunded_at.isoformat() if delivery.refunded_at else None,
    }


def list_deliveries(
    deliveries: DeliveryRepository,
    cache: RedisCache,
    *,
    page: int,
    size: int,
    status: str | None,
    customer_id: UUID | None,
    driver_id: UUID | None,
    start: datetime | None,
    end: datetime | None,
    has_refund: bool | None,
) -> tuple[dict, bool]:
    if page < 1 or size < 1:
        raise DomainError("page and size start at 1")
    key = "list:" + "|".join(
        [
            f"page={page}",
            f"size={size}",
            f"status={status}",
            f"customer={customer_id}",
            f"driver={driver_id}",
            f"start={start}",
            f"end={end}",
            f"refund={has_refund}",
        ]
    )
    hit = cache.get(key)
    if hit is not None:
        return hit, True
    statement = _filtered(status, customer_id, driver_id, start, end, has_refund)
    total = deliveries.count(select(func.count()).select_from(statement.subquery()))
    rows = deliveries.fetch(
        statement.order_by(Delivery.occurred_at).limit(size).offset((page - 1) * size)
    )
    payload = {"total": total or 0, "page": page, "size": size, "rows": [_dump(*row) for row in rows]}
    cache.set(key, payload)
    return payload, False


def summary(deliveries: DeliveryRepository, cache: RedisCache) -> tuple[dict, bool]:
    hit = cache.get("summary")
    if hit is not None:
        return hit, True
    rows = deliveries.fetch(select(Delivery.status, func.count()).group_by(Delivery.status))
    payload = {status: count for status, count in rows}
    cache.set("summary", payload)
    return payload, False
