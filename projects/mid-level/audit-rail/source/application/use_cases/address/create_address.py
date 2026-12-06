from application.use_cases.audit.record_audit_event import record_audit_event
from application.use_cases.guards import require_text
from application.use_cases.guards import require_whole_number
from domain.entities.address import Address
from domain.enums.country import Country
from domain.enums.parse_enum import parse_enum
from domain.exceptions.business_rule_error import BusinessRuleError
from domain.exceptions.validation_error import ValidationError
from domain.unit_of_work import UnitOfWork


class CreateAddressUseCase:
    def __init__(self, unit_of_work: UnitOfWork):
        self._unit_of_work = unit_of_work

    def execute(
        self,
        street: str,
        number: int,
        complement: str,
        neighborhood: str,
        city: str,
        state: str,
        zip_code: str,
        country: str,
    ) -> Address:
        street = require_text(street, "Street", 255)
        require_whole_number(number, "Number")
        complement = "" if not isinstance(complement, str) else complement.strip()
        if len(complement) > 255:
            raise ValidationError("Complement must be at most 255 characters.")
        neighborhood = require_text(neighborhood, "Neighborhood", 100)
        city = require_text(city, "City", 100)
        state = require_text(state, "State", 100)
        zip_code = require_text(zip_code, "Zip", 20)
        country = parse_enum(Country, country).value
        with self._unit_of_work as unit_of_work:
            existing = unit_of_work.addresses.find_by_zip_country_number(
                zip_code, country, number
            )
            if existing is not None:
                raise BusinessRuleError(
                    "An address with this zip, country, and number already exists."
                )
            address = Address(
                id=None,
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
