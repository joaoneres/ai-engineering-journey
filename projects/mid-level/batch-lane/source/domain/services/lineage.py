"""Build the path a record took from origin to the final layer."""

LOAD_STAGES = "ingestion,validation,transformation,load"
CONSOLIDATED_STAGES = LOAD_STAGES + ",consolidated"

_TABLES = {
    "collection": "collections",
    "delivery": "deliveries",
    "occurrence": "occurrences",
}


def operational_destination(table):
    """The operational table is the first destination after load."""
    return table


def consolidated_destination(table, day):
    """The daily folder and the processed date partition after consolidation."""
    return "{0};daily_operations/{1};processed/date={1}".format(table, day)


def table_for_record_type(record_type):
    return _TABLES.get(record_type)
