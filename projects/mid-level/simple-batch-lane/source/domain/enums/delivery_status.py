from enum import Enum


class DeliveryStatus(str, Enum):
    DELIVERED = "delivered"
    FAILED = "failed"
    IN_TRANSIT = "in_transit"
