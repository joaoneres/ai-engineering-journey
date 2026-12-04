from infrastructure.database.connection import SessionLocal
from infrastructure.repositories.address_repository import SqlAlchemyAddressRepository
from infrastructure.repositories.customer_repository import SqlAlchemyCustomerRepository
from infrastructure.repositories.delivery_repository import SqlAlchemyDeliveryRepository
from infrastructure.repositories.driver_repository import SqlAlchemyDriverRepository
from infrastructure.repositories.occurrence_repository import SqlAlchemyOccurrenceRepository
from infrastructure.repositories.payment_repository import SqlAlchemyPaymentRepository


class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory=SessionLocal):
        self._session_factory = session_factory
        self._session = None

    def __enter__(self):
        self._session = self._session_factory()
        self.addresses = SqlAlchemyAddressRepository(session=self._session)
        self.customers = SqlAlchemyCustomerRepository(session=self._session)
        self.drivers = SqlAlchemyDriverRepository(session=self._session)
        self.deliveries = SqlAlchemyDeliveryRepository(session=self._session)
        self.occurrences = SqlAlchemyOccurrenceRepository(session=self._session)
        self.payments = SqlAlchemyPaymentRepository(session=self._session)
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is not None:
                self.rollback()
        finally:
            self._session.close()
            self._session = None

    def commit(self):
        self._session.commit()

    def rollback(self):
        self._session.rollback()
