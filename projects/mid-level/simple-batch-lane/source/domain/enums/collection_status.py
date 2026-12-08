from enum import Enum


class CollectionStatus(str, Enum):
    PENDING = "pending"
    COLLECTED = "collected"
    IN_TRANSIT = "in_transit"
    DELAYED = "delayed"
    CANCELED = "canceled"
