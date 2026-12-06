import sys
from datetime import datetime, timedelta
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2]
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from domain.entities.address import Address
from domain.enums.delivery_payment_status import DeliveryPaymentStatus
from domain.enums.occurrence_status import OccurrenceStatus
from domain.enums.occurrence_type import OccurrenceType
from domain.enums.payment_status import PaymentStatus
from domain.entities.customer import Customer
from domain.entities.delivery import Delivery
from domain.entities.driver import Driver
from domain.entities.occurrence import Occurrence
from domain.entities.payment import Payment
from sqlalchemy import text

from infrastructure.database.postgres import SessionLocal
from infrastructure.repositories.address_repository import SqlAlchemyAddressRepository
from infrastructure.repositories.customer_repository import SqlAlchemyCustomerRepository
from infrastructure.repositories.delivery_repository import SqlAlchemyDeliveryRepository
from infrastructure.repositories.driver_repository import SqlAlchemyDriverRepository
from infrastructure.repositories.occurrence_repository import SqlAlchemyOccurrenceRepository
from infrastructure.repositories.payment_repository import SqlAlchemyPaymentRepository


def main():
    session = SessionLocal()
    try:
        addresses = SqlAlchemyAddressRepository(session=session)
        customers = SqlAlchemyCustomerRepository(session=session)
        drivers = SqlAlchemyDriverRepository(session=session)
        deliveries = SqlAlchemyDeliveryRepository(session=session)
        payments = SqlAlchemyPaymentRepository(session=session)
        occurrences = SqlAlchemyOccurrenceRepository(session=session)
        saved_addresses = [addresses.save(address) for address in _addresses()]
        saved_customers = [customers.save(customer) for customer in _customers()]
        saved_drivers = [drivers.save(driver) for driver in _drivers()]
        saved_deliveries = [
            deliveries.save(delivery)
            for delivery in _deliveries(saved_addresses, saved_customers, saved_drivers)
        ]
        saved_payments = [
            payments.save(payment) for payment in _payments(saved_deliveries)
        ]
        saved_occurrences = [
            occurrences.save(occurrence)
            for occurrence in _occurrences(saved_deliveries, saved_drivers)
        ]
        _sync_identity(session)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    print(
        "Seed applied: {addresses} addresses, {customers} customers, {drivers} drivers, {deliveries} deliveries, {payments} payments, {occurrences} occurrences.".format(
            addresses=len(saved_addresses),
            customers=len(saved_customers),
            drivers=len(saved_drivers),
            deliveries=len(saved_deliveries),
            payments=len(saved_payments),
            occurrences=len(saved_occurrences),
        )
    )


def _addresses():
    return [
        Address(1, "Rua das Flores", 10, "", "Centro", "São Paulo", "SP", "01001000", "BRA"),
        Address(2, "Avenida Brasil", 200, "apto 4", "Copacabana", "Rio de Janeiro", "RJ", "22041080", "BRA"),
        Address(3, "Rua Augusta", 1500, "", "Consolação", "São Paulo", "SP", "01304001", "BRA"),
        Address(4, "Market Street", 50, "suite 2", "Downtown", "San Francisco", "CA", "94105001", "USA"),
        Address(5, "Avenida Corrientes", 800, "", "San Nicolás", "Buenos Aires", "CABA", "C1043001", "ARG"),
        Address(6, "Rua Augusta", 12, "", "Baixa", "Lisboa", "Lisboa", "1100022", "PRT"),
    ]


def _customers():
    return [
        Customer(1, "Ana Lima", "ana.lima@example.com", "11999990001", 32, "11111111111"),
        Customer(2, "Bruno Souza", "bruno.souza@example.com", "11999990002", 41, "22222222222"),
        Customer(3, "Carla Dias", "carla.dias@example.com", "11999990003", 27, "33333333333"),
        Customer(4, "Davi Nunes", "davi.nunes@example.com", "21999990004", 55, "66666666666"),
        Customer(5, "Eva Martins", "eva.martins@example.com", "31999990005", 19, "77777777777"),
    ]


def _drivers():
    return [
        Driver(1, "Diego Alves", "11988880001", "44444444444"),
        Driver(2, "Elena Rocha", "11988880002", "55555555555"),
        Driver(3, "Fábio Pires", "41988880003", "88888888888"),
    ]


def _deliveries(addresses, customers, drivers):
    plan = [
        (1, 0, 0, 0, 1050, DeliveryPaymentStatus.PAID, _at(0, 9)),
        (2, 1, 1, 1, 2590, DeliveryPaymentStatus.PAID, _at(0, 11)),
        (3, 2, 2, 0, 780, DeliveryPaymentStatus.PENDING, _at(3, 14)),
        (4, 3, 3, 2, 4300, DeliveryPaymentStatus.PENDING, _at(3, 16)),
        (5, 1, 1, 0, 1500, DeliveryPaymentStatus.CANCELLED, _at(20, 10)),
        (6, 4, 4, 1, 3200, DeliveryPaymentStatus.CANCELLED, _at(20, 15)),
        (7, 5, 2, 2, 6400, DeliveryPaymentStatus.PENDING, _at(0, 18)),
    ]
    return [
        Delivery(
            delivery_id,
            addresses[address_index],
            customers[customer_index],
            drivers[driver_index],
            price,
            status,
            date,
        )
        for delivery_id, address_index, customer_index, driver_index, price, status, date in plan
    ]


def _payments(deliveries):
    by_id = {delivery.id: delivery for delivery in deliveries}
    rows = [
        (1, 1, "pix", 1050, PaymentStatus.PAID, False, _at(0, 10)),
        (2, 2, "boleto", 2590, PaymentStatus.PAID, False, _at(0, 11)),
        (3, 3, "credit_card", 780, PaymentStatus.PENDING, False, None),
        (4, 4, "pix", 4300, PaymentStatus.CANCELLED, False, _at(3, 9, 30)),
        (5, 5, "credit_card", 1500, PaymentStatus.REFUNDED, True, _at(3, 16)),
        (6, 6, "pix", 2000, PaymentStatus.REFUNDED, True, _at(20, 10)),
        (7, 6, "boleto", 1200, PaymentStatus.REFUNDED, True, _at(20, 15)),
        (8, 7, "pix", 2100, PaymentStatus.PAID, False, _at(0, 9)),
        (9, 7, "boleto", 2100, PaymentStatus.PENDING, False, None),
        (10, 7, "credit_card", 2200, PaymentStatus.PAID, False, _at(3, 12)),
    ]
    return [
        Payment(
            payment_id,
            by_id[delivery_id],
            method,
            amount,
            status,
            paid_at,
            "BRL",
            refunded,
        )
        for payment_id, delivery_id, method, amount, status, refunded, paid_at in rows
    ]


def _occurrences(deliveries, drivers):
    by_id = {delivery.id: delivery for delivery in deliveries}
    return [
        Occurrence(
            1,
            by_id[1],
            drivers[0],
            OccurrenceType.DELAY,
            "Delivery delayed by 40 minutes",
            _at(0, 18),
            OccurrenceStatus.OPEN,
        ),
        Occurrence(
            2,
            by_id[2],
            drivers[1],
            OccurrenceType.DAMAGE,
            "Package crushed on delivery",
            _at(0, 19, 30),
            OccurrenceStatus.OPEN,
        ),
        Occurrence(
            3,
            by_id[3],
            drivers[0],
            OccurrenceType.INCOMPLETE,
            "Only half of the shipment was delivered",
            _at(3, 17),
            OccurrenceStatus.CLOSED,
        ),
        Occurrence(
            4,
            by_id[6],
            drivers[1],
            OccurrenceType.LOSS,
            "One parcel was not found",
            _at(20, 20),
            OccurrenceStatus.RESOLVED,
        ),
        Occurrence(
            5,
            by_id[7],
            drivers[2],
            OccurrenceType.DELAY,
            "Occurrence recorded by mistake",
            _at(3, 21),
            OccurrenceStatus.CANCELLED,
        ),
    ]


def _sync_identity(session):
    tables = (
        "addresses",
        "customers",
        "drivers",
        "deliveries",
        "payments",
        "occurrences",
    )
    for table in tables:
        session.execute(
            text(
                "SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                "COALESCE((SELECT MAX(id) FROM {table}), 1))".format(table=table)
            )
        )


def _at(days_ago, hour, minute=0):
    moment = datetime.now() - timedelta(days=days_ago)
    return moment.replace(hour=hour, minute=minute, second=0, microsecond=0)


if __name__ == "__main__":
    main()
