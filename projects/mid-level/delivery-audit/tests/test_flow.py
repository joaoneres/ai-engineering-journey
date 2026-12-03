from uuid import UUID

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.audit.observer import AuditObserver
from app.delivery.repository import DeliveryRepository
from app.delivery.model import Delivery
from app.delivery.queries import JOIN_SQL, list_deliveries, run_join
from app.refund.errors import RefundInvalid
from app.refund.model import Refund
from app.refund.service import approve_refund
from app.seeds.seed import load_seed, uid
from app.shared.cache import RedisCache
from app.shared.db import Base, make_session_factory
from app.shared.uow import UnitOfWork


class FakeRedis:
    def __init__(self) -> None:
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self.data[key] = value

    def incr(self, key):
        self.data[key] = int(self.data.get(key) or 0) + 1
        return self.data[key]


class MemoryStore:
    def __init__(self) -> None:
        self.events = []

    def append(self, event) -> None:
        self.events.append(event)


def database() -> tuple[Session, object]:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    session = factory()
    load_seed(session)
    session.commit()
    return session, factory


def test_joins_and_page() -> None:
    session, _factory = database()
    deliveries = DeliveryRepository(session)
    assert "INNER JOIN" in JOIN_SQL["inner"]
    assert "LEFT JOIN" in JOIN_SQL["left"]
    assert "RIGHT JOIN" in JOIN_SQL["right"]

    right = run_join(deliveries, "right")
    helo = next(row for row in right if row["driver"] == "Helo")
    assert helo["delivery_id"] is None

    left = run_join(deliveries, "left")
    missing = [row for row in left if row["incident"] is None]
    assert missing

    inner = run_join(deliveries, "inner")
    assert all(row["customer"] and row["driver"] for row in inner)

    cache = RedisCache(FakeRedis())
    first, cached = list_deliveries(
        deliveries, cache, page=2, size=10,
        status=None, customer_id=None, driver_id=None,
        start=None, end=None, has_refund=None,
    )
    assert first["total"] == 15
    assert len(first["rows"]) == 5
    assert cached is False
    _again, cached = list_deliveries(
        deliveries, cache, page=2, size=10,
        status=None, customer_id=None, driver_id=None,
        start=None, end=None, has_refund=None,
    )
    assert cached is True

    ana = uid("customer-Ana")
    filtered, _cached = list_deliveries(
        deliveries, RedisCache(FakeRedis()), page=1, size=10,
        status="delayed", customer_id=ana, driver_id=None,
        start=None, end=None, has_refund=True,
    )
    assert filtered["total"] >= 1
    assert all(row["status"] == "delayed" and row["customer"] == "Ana" for row in filtered["rows"])


def test_approve_commits_and_rollback_restores() -> None:
    _session, factory = database()
    pending = [uid("refund-0"), uid("refund-3")]
    store = MemoryStore()
    cache = RedisCache(FakeRedis())
    observer = AuditObserver(store)
    status = approve_refund(pending[0], "finance", False, UnitOfWork(factory, observer), cache)
    assert status == "approved"
    assert store.events[0].kind == "refund_approved"
    assert int(cache.client.get("filafacil:gen")) == 1

    try:
        approve_refund(pending[1], "finance", True, UnitOfWork(factory, AuditObserver(store)), cache)
        raised = False
    except RuntimeError:
        raised = True
    assert raised
    check = factory()
    assert check.get(Refund, pending[1]).status == "pending"
    delivery = check.get(Delivery, UUID(str(check.get(Refund, pending[1]).delivery_id)))
    assert delivery.refunded_at is None
    check.close()

    try:
        approve_refund(pending[0], "finance", False, UnitOfWork(factory, AuditObserver(MemoryStore())), cache)
        raised = False
    except RefundInvalid:
        raised = True
    assert raised
