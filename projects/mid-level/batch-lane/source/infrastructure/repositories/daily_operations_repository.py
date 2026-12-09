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
    "late_arrival",
)
_COLLECTIONS = """
SELECT
    collections.collection_code,
    collections.status,
    collections.region,
    collections.operation_date,
    collections.late_arrival,
    clients.client_code,
    clients.name AS client_name
FROM collections
JOIN clients ON clients.id = collections.client_id
WHERE collections.deleted = 0
"""
_DELIVERIES = """
SELECT
    deliveries.delivery_id,
    deliveries.final_status,
    deliveries.late,
    collections.collection_code,
    collections.region,
    collections.operation_date,
    deliveries.late_arrival,
    clients.client_code,
    clients.name AS client_name,
    units.unit_code
FROM deliveries
JOIN collections ON collections.id = deliveries.collection_id
JOIN clients ON clients.id = collections.client_id
JOIN units ON units.id = deliveries.unit_id
WHERE deliveries.deleted = 0
"""
_OCCURRENCES = """
SELECT
    occurrences.occurrence_id,
    occurrences.resolution_status,
    collections.collection_code,
    collections.region,
    collections.operation_date,
    occurrences.late_arrival,
    clients.client_code,
    clients.name AS client_name
FROM occurrences
JOIN collections ON collections.id = occurrences.collection_id
JOIN clients ON clients.id = collections.client_id
WHERE occurrences.deleted = 0
"""
_INSERT = "INSERT INTO daily_operations ({0}) VALUES ({1})".format(
    ", ".join(_COLUMNS),
    ", ".join(["?"] * len(_COLUMNS)),
)


class DailyOperationsRepository:
    def __init__(self, manager):
        self._manager = manager

    def has_date(self, day):
        rows = self._manager.query(
            "SELECT 1 AS found FROM daily_operations WHERE operation_date = ? LIMIT 1",
            [day],
        )
        return bool(rows)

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

    def list_dates(self):
        rows = self._manager.query(
            "SELECT DISTINCT operation_date FROM daily_operations ORDER BY operation_date"
        )
        return [row["operation_date"] for row in rows]

    def list_dates_for(self, column, value):
        if column not in ("client_code", "unit_code"):
            raise ValueError("Invalid column: {0}".format(column))
        if value is None:
            return []
        rows = self._manager.query(
            "SELECT DISTINCT operation_date FROM daily_operations "
            "WHERE {0} = ? ORDER BY operation_date".format(column),
            [value],
        )
        return [row["operation_date"] for row in rows]

    def drop_date(self, day):
        self._manager.execute(
            "DELETE FROM daily_operations WHERE operation_date = ?",
            [day],
        )

    def replace_date(self, day, rows):
        self.drop_date(day)
        for row in rows:
            self._manager.execute(_INSERT, [row[column] for column in _COLUMNS])
