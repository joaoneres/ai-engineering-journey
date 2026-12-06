from application.use_cases.audit.record_audit_event import record_audit_event
from domain.entities.address import Address
from domain.unit_of_work import UnitOfWork


class CreateAddressUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        address_id: int,
        street: str,
        number: int,
        complement: str,
        neighborhood: str,
        city: str,
        state: str,
        zip_code: str,
        country: str,
    ) -> Address:
        with self._unit_of_work as unit_of_work:
            address = Address(
                id=address_id,
                street=street,
                number=number,
                complement=complement,
                neighborhood=neighborhood,
                city=city,
                state=state,
                zip=zip_code,
                country=country,
            )
            saved = unit_of_work.addresses.save(address)
            unit_of_work.commit()
            record_audit_event(
                unit_of_work,
                "create_address",
                "address",
                None,
                {"id": saved.id, "zip": saved.zip, "country": saved.country},
            )
            return saved
