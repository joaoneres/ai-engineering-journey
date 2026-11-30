"""Priority from the city on the DTO."""

from domain.pickup_dto import PickupDTO

_PRIORITY_CITIES = {"sao paulo"}


class CityStrategy:
    """A listed city produces a higher priority number."""

    def prioritize(self, dto: PickupDTO) -> int:
        """Read dto.city. Sao Paulo is 3. Every other city is 1."""
        city = dto.city.strip().casefold()
        if city in _PRIORITY_CITIES:
            return 3
        return 1
