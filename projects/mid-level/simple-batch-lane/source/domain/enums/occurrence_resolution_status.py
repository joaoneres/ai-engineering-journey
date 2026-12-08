from enum import Enum


class OccurrenceResolutionStatus(str, Enum):
    OPEN = "open"
    RESOLVED = "resolved"
