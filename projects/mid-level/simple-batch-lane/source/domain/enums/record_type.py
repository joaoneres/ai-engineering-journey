from enum import Enum


class RecordType(str, Enum):
    COLLECTION = "collection"
    DELIVERY = "delivery"
    OCCURRENCE = "occurrence"
