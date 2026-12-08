_COLUMNS = (
    "record_type",
    "code",
    "collection_code",
    "client_code",
    "client_name",
    "unit_code",
    "region",
    "status",
    "operation_date",
    "execution_version",
)
_COLLECTIONS = """
SELECT
    collections.collection_code,
    collections.status,
    collections.region,
    collections.operation_date,
    clients.client_code,
    clients.name AS client_name
FROM collections
JOIN clients ON clients.id = collections.client_id
"""
_DELIVERIES = """
SELECT
    deliveries.delivery_id,
    deliveries.final_status,
    deliveries.late,
    collections.collection_code,
    collections.region,
    collections.operation_date,
    clients.client_code,
    clients.name AS client_name,
    units.unit_code
FROM deliveries
JOIN collections ON collections.id = deliveries.collection_id
JOIN clients ON clients.id = collections.client_id
JOIN units ON units.id = deliveries.unit_id
"""
_OCCURRENCES = """
SELECT
    occurrences.occurrence_id,
    occurrences.resolution_status,
    collections.collection_code,
    collections.region,
    collections.operation_date,
    clients.client_code,
    clients.name AS client_name
FROM occurrences
JOIN collections ON collections.id = occurrences.collection_id
JOIN clients ON clients.id = collections.client_id
"""
_INSERT = "INSERT INTO daily_operations ({0}) VALUES ({1})".format(
    ", ".join(_COLUMNS),
    ", ".join(["?"] * len(_COLUMNS)),
)


class SqliteDailyOperationsRepository:
    def __init__(self, manager):
        self._manager = manager

    def list_all(self):
        return self._manager.query(
            "SELECT * FROM daily_operations ORDER BY operation_date, id"
        )

    def list_collections(self):
        return self._manager.query(_COLLECTIONS)

    def list_deliveries(self):
        return self._manager.query(_DELIVERIES)

    def list_occurrences(self):
        return self._manager.query(_OCCURRENCES)

    def replace_date(self, day, rows):
        self._manager.execute(
            "DELETE FROM daily_operations WHERE operation_date = ?",
            [day],
        )
        for row in rows:
            self._manager.execute(_INSERT, [row[column] for column in _COLUMNS])
