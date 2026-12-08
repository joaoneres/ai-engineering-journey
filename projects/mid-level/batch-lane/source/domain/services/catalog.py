from collections import namedtuple

from domain.enums import CollectionStatus
from domain.enums import DeliveryStatus
from domain.enums import OccurrenceResolutionStatus
from domain.enums import OccurrenceSeverity
from domain.enums import OccurrenceType
from domain.enums import Region

Field = namedtuple("Field", ["name", "kind", "required"])
Parent = namedtuple("Parent", ["payload", "parent_table", "child_column", "required"])

DESTINATIONS = ("clients", "units", "collections", "deliveries", "occurrences")


def queue_rank(table):
    try:
        return DESTINATIONS.index(table)
    except ValueError:
        return len(DESTINATIONS)


def child_links(parent_table):
    links = []
    for table, spec in SPEC.items():
        for parent in spec["parents"]:
            if parent.parent_table == parent_table:
                links.append((table, parent.payload))
    return links

SPEC = {
    "clients": {
        "code": "client_code",
        "fields": (
            Field("client_code", "text", True),
            Field("name", "text", True),
            Field("segment", "text", True),
            Field("city", "text", True),
            Field("state", "text", True),
            Field("region", Region, True),
            Field("active", "bool", True),
        ),
        "parents": (),
    },
    "units": {
        "code": "unit_code",
        "fields": (
            Field("unit_code", "text", True),
            Field("region", Region, True),
        ),
        "parents": (),
    },
    "collections": {
        "code": "collection_code",
        "fields": (
            Field("collection_code", "text", True),
            Field("region", Region, True),
            Field("owner", "text", True),
            Field("status", CollectionStatus, True),
            Field("expected_deadline", "date", True),
            Field("actual_deadline", "date", False),
            Field("operation_date", "date", True),
        ),
        "parents": (
            Parent("client_code", "clients", "client_id", True),
        ),
    },
    "deliveries": {
        "code": "delivery_id",
        "fields": (
            Field("delivery_id", "text", True),
            Field("region", Region, True),
            Field("unit", "text", True),
            Field("channel", "text", True),
            Field("delivered_at", "date", False),
            Field("original_deadline", "date", True),
            Field("final_status", DeliveryStatus, True),
            Field("late", "bool", True),
            Field("success", "bool", True),
        ),
        "parents": (
            Parent("collection_code", "collections", "collection_id", True),
            Parent("client_code", "clients", "client_id", True),
            Parent("unit", "units", "unit_id", True),
        ),
    },
    "occurrences": {
        "code": "occurrence_id",
        "fields": (
            Field("occurrence_id", "text", True),
            Field("type", OccurrenceType, True),
            Field("description", "text", True),
            Field("timestamp", "timestamp", True),
            Field("owner", "text", True),
            Field("severity", OccurrenceSeverity, True),
            Field("resolution_status", OccurrenceResolutionStatus, True),
        ),
        "parents": (
            Parent("collection_code", "collections", "collection_id", True),
            Parent("delivery_id", "deliveries", "delivery_id", False),
        ),
    },
}
