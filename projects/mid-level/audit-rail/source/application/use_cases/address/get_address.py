from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_id
from domain.entities.address import Address
from domain.exceptions.not_found import NotFound
from domain.unit_of_work import UnitOfWork


class GetAddressUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, address_id: int) -> Address:
        require_id(address_id, "Address id")
        with self._unit_of_work as unit_of_work:
            address = unit_of_work.addresses.get_by_id(address_id)
            record_audit_event(
                unit_of_work,
                "get_address",
                "address",
                None,
                None if address is None else {"id": address.id},
            )
            if address is None:
                raise NotFound("Address was not found.")
            return address
