from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_text
from application.use_cases.guards import require_whole_number
from domain.entities.address import Address
from domain.enums.country import Country
from domain.enums.parse_enum import parse_enum
from domain.exceptions.not_found import NotFound
from domain.unit_of_work import UnitOfWork


class FindAddressByZipCountryNumberUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, zip_code: str, country: str, number: int) -> Address:
        zip_code = require_text(zip_code, "Zip", 20)
        country = parse_enum(Country, country).value
        require_whole_number(number, "Number")
        with self._unit_of_work as unit_of_work:
            address = unit_of_work.addresses.find_by_zip_country_number(
                zip_code, country, number
            )
            record_audit_event(
                unit_of_work,
                "find_address",
                "address",
                None,
                None if address is None else {"id": address.id},
            )
            if address is None:
                raise NotFound("Address was not found.")
            return address
