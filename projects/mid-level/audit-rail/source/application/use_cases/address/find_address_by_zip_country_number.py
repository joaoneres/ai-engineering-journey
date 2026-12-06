from typing import Optional

from application.use_cases.audit.record_audit_event import record_audit_event
from domain.entities.address import Address
from domain.unit_of_work import UnitOfWork


class FindAddressByZipCountryNumberUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(self, zip_code: str, country: str, number: int) -> Optional[Address]:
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
            return address
