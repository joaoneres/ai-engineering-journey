from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_text
from domain.entities.customer import Customer
from domain.exceptions.validation_error import ValidationError
from domain.unit_of_work import UnitOfWork


class CreateCustomerUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        full_name: str,
        email: str,
        phone: str,
        age: int,
        document: str,
    ) -> Customer:
        full_name = require_text(full_name, "Full name", 255)
        email = require_text(email, "Email", 255)
        phone = require_text(phone, "Phone", 30)
        if isinstance(age, bool) or not isinstance(age, int) or age < 0:
            raise ValidationError("Age must be a whole number.")
        document = require_text(document, "Document", 50)
        with self._unit_of_work as unit_of_work:
            customer = Customer(
                id=None,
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
