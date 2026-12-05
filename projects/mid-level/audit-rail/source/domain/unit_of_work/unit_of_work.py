from typing import Protocol

from domain.repositories.address_repository import AddressRepository
from domain.repositories.audit_event_repository import AuditEventRepository
from domain.repositories.customer_repository import CustomerRepository
from domain.repositories.delivery_repository import DeliveryRepository
from domain.repositories.driver_repository import DriverRepository
from domain.repositories.occurrence_repository import OccurrenceRepository
from domain.repositories.payment_repository import PaymentRepository


class UnitOfWork(Protocol):
    addresses: AddressRepository
    customers: CustomerRepository
    drivers: DriverRepository
    deliveries: DeliveryRepository
    occurrences: OccurrenceRepository
    payments: PaymentRepository
    audit_events: AuditEventRepository

    def commit(self) -> None:
        ...

    def rollback(self) -> None:
        ...

    def __enter__(self) -> "UnitOfWork":
        ...

    def __exit__(self, exc_type, exc, tb) -> None:
        ...
