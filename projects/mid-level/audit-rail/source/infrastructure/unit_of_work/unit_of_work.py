from redis import Redis

from infrastructure.database.postgres import SessionLocal
from infrastructure.repositories.address_repository import SqlAlchemyAddressRepository
from infrastructure.repositories.audit_event_repository import MongoAuditEventRepository
from infrastructure.repositories.customer_repository import SqlAlchemyCustomerRepository
from infrastructure.repositories.delivery_repository import SqlAlchemyDeliveryRepository
from infrastructure.repositories.driver_repository import SqlAlchemyDriverRepository
from infrastructure.repositories.occurrence_repository import SqlAlchemyOccurrenceRepository
from infrastructure.repositories.payment_repository import SqlAlchemyPaymentRepository


class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory=SessionLocal, redis_client=None):
        self._session_factory = session_factory
        self._redis_client = redis_client
        self._session = None
        self.redis = None

    def __enter__(self):
        self._session = self._session_factory()
        self.redis = self._redis_client or Redis(
            host="localhost", port=6380, decode_responses=True
        )
        self.addresses = SqlAlchemyAddressRepository(session=self._session)
        self.customers = SqlAlchemyCustomerRepository(session=self._session)
        self.drivers = SqlAlchemyDriverRepository(session=self._session)
        self.deliveries = SqlAlchemyDeliveryRepository(session=self._session)
        self.occurrences = SqlAlchemyOccurrenceRepository(session=self._session)
        self.payments = SqlAlchemyPaymentRepository(session=self._session)
        self.audit_events = MongoAuditEventRepository()
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is not None:
                self.rollback()
        finally:
            self._session.close()
            self._session = None
            if self._redis_client is None and self.redis is not None:
                self.redis.close()
            self.redis = None

    def commit(self):
        self._session.commit()

    def rollback(self):
        self._session.rollback()
