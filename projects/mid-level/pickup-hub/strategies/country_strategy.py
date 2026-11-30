"""Priority from the destination country on the DTO."""

from domain.pickup_dto import PickupDTO

_PRIORITY_COUNTRIES = {"united states", "usa"}


class CountryStrategy:
    """A listed country produces a higher priority number."""

    def prioritize(self, dto: PickupDTO) -> int:
        """Read dto.country. United States is 3. Every other country is 1."""
        country = dto.country.strip().casefold()
        if country in _PRIORITY_COUNTRIES:
            return 3
        return 1
