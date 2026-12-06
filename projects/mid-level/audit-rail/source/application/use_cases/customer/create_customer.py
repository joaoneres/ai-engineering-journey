from application.use_cases.audit.record_audit_event import record_audit_event
from domain.entities.customer import Customer
from domain.unit_of_work import UnitOfWork


class CreateCustomerUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        customer_id: int,
        full_name: str,
        email: str,
        phone: str,
        age: int,
        document: str,
    ) -> Customer:
        with self._unit_of_work as unit_of_work:
            customer = Customer(
                id=customer_id,
                full_name=full_name,
                email=email,
                phone=phone,
                age=age,
                document=document,
            )
            saved = unit_of_work.customers.save(customer)
            unit_of_work.commit()
            record_audit_event(
                unit_of_work,
                "create_customer",
                "customer",
                None,
                {"id": saved.id, "full_name": saved.full_name},
            )
            return saved
