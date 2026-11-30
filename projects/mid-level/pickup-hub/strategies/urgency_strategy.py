"""Priority from the urgency flag on the DTO."""

from domain.pickup_dto import PickupDTO
from domain.values import Urgency

_URGENCY_PRIORITY = {Urgency.HIGH: 3, Urgency.MEDIUM: 2, Urgency.LOW: 1}


class UrgencyStrategy:
    """Higher urgency produces a higher priority number."""

    def prioritize(self, dto: PickupDTO) -> int:
        """Read dto.urgency and return 3, 2, or 1."""
        try:
            urgency = Urgency.parse(dto.urgency)
        except ValueError:
            return 1
        return _URGENCY_PRIORITY[urgency]
