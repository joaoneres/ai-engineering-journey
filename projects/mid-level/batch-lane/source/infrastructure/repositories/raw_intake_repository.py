from domain.services.catalog import DESTINATIONS
from domain.services.catalog import SPEC

_ORDER = """
ORDER BY CASE target_table
    WHEN 'clients' THEN 0
    WHEN 'units' THEN 1
    WHEN 'drivers' THEN 2
    WHEN 'collections' THEN 3
    WHEN 'tickets' THEN 4
    WHEN 'deliveries' THEN 5
    WHEN 'routes' THEN 6
    WHEN 'occurrences' THEN 7
    ELSE 8
END,
ingested_at DESC
"""
_ELIGIBLE = """
SELECT *
FROM raw_intake
WHERE status = 'pending'
  AND (next_eligible_at IS NULL OR next_eligible_at <= ?)
""" + _ORDER
_PENDING = """
SELECT *
FROM raw_intake
WHERE status = 'pending'
""" + _ORDER
_INSERT = """
INSERT INTO raw_intake (
    source_file,
    source_format,
    raw_payload,
    ingested_at,
    status,
    target_table,
    attempt_count,
    source_name
) VALUES (?, ?, ?, ?, 'pending', ?, 0, ?)
"""


class RawIntakeRepository:
    def __init__(self, manager):
        self._manager = manager

    def list_codes(self, target_table, source_file=None, source_name=None):
        self._require_destination(target_table)
        field = SPEC[target_table]["code"]
        if not field.replace("_", "").isalnum():
            raise ValueError("Unknown destination: {0}".format(target_table))
        sql = (
            "SELECT json_extract(raw_payload, '$.{0}') AS code "
            "FROM raw_intake WHERE target_table = ?".format(field)
        )
        params = [target_table]
        if source_file is not None:
            sql += " AND source_file = ?"
            params.append(source_file)
        if source_name is not None:
            sql += " AND source_name = ?"
            params.append(source_name)
        rows = self._manager.query(sql, params)
        return {row["code"] for row in rows if row["code"] is not None}

    def list_payloads(self, target_table, source_file=None, source_name=None):
        self._require_destination(target_table)
        field = SPEC[target_table]["code"]
        if not field.replace("_", "").isalnum():
            raise ValueError("Unknown destination: {0}".format(target_table))
        sql = (
            "SELECT json_extract(raw_payload, '$.{0}') AS code, raw_payload, ingested_at "
            "FROM raw_intake WHERE target_table = ?".format(field)
        )
        params = [target_table]
        if source_file is not None:
            sql += " AND source_file = ?"
            params.append(source_file)
        if source_name is not None:
            sql += " AND source_name = ?"
            params.append(source_name)
        sql += " ORDER BY ingested_at"
        found = {}
        for row in self._manager.query(sql, params):
            if row["code"] is not None:
                found[row["code"]] = row["raw_payload"]
        return found

    def list_since(self, source_name, ingested_at):
        return self._manager.query(
            "SELECT * FROM raw_intake WHERE source_name = ? AND ingested_at >= ? "
            "ORDER BY ingested_at, id",
            [source_name, ingested_at],
        )

    def list_same_code(self, target_table, code):
        self._require_destination(target_table)
        field = SPEC[target_table]["code"]
        if not field.replace("_", "").isalnum():
            raise ValueError("Unknown destination: {0}".format(target_table))
        return self._manager.query(
            "SELECT * FROM raw_intake WHERE target_table = ? "
            "AND json_extract(raw_payload, '$.{0}') = ?".format(field),
            [target_table, code],
        )

    def add_pending(self, records):
        for record in records:
            self._manager.execute(
                _INSERT,
                [
                    record["source_file"],
                    record["source_format"],
                    record["raw_payload"],
                    record["ingested_at"],
                    record["target_table"],
                    record.get("source_name") or "",
                ],
            )

    def count_valid(self):
        rows = self._manager.query(
            "SELECT COUNT(*) AS total FROM raw_intake WHERE status = 'valid'"
        )
        return rows[0]["total"]

    def list_queue(self, as_of):
        if as_of is None:
            return self._manager.query(_PENDING)
        return self._manager.query(_ELIGIBLE, [as_of])

    def list_all(self, status=None):
        if status is None:
            return self._manager.query("SELECT * FROM raw_intake ORDER BY id")
        return self._manager.query(
            "SELECT * FROM raw_intake WHERE status = ? ORDER BY id",
            [status],
        )

    def list_pending_for(self, target_table):
        self._require_destination(target_table)
        return self._manager.query(
            "SELECT * FROM raw_intake WHERE status = 'pending' AND target_table = ?",
            [target_table],
        )

    def clear_wait(self, row_id):
        self._manager.execute(
            "UPDATE raw_intake SET next_eligible_at = NULL WHERE id = ?",
            [row_id],
        )

    def mark_valid(self, row_id, processed_at, late_arrival=0):
        self._manager.execute(
            """
            UPDATE raw_intake
            SET status = 'valid',
                rejection_reason = NULL,
                processed_at = ?,
                next_eligible_at = NULL,
                late_arrival = ?
            WHERE id = ?
            """,
            [processed_at, late_arrival, row_id],
        )

    def mark_deduplicated(self, row_id):
        self._manager.execute(
            """
            UPDATE raw_intake
            SET status = 'deduplicated',
                next_eligible_at = NULL
            WHERE id = ?
            """,
            [row_id],
        )

    def mark_rejected(self, row_id, reason):
        self._manager.execute(
            """
            UPDATE raw_intake
            SET status = 'rejected',
                rejection_reason = ?,
                next_eligible_at = NULL
            WHERE id = ?
            """,
            [reason, row_id],
        )

    def mark_waiting(self, row_id, reason, attempt_count, next_eligible_at):
        self._manager.execute(
            """
            UPDATE raw_intake
            SET status = 'pending',
                rejection_reason = ?,
                attempt_count = ?,
                next_eligible_at = ?
            WHERE id = ?
            """,
            [reason, attempt_count, next_eligible_at, row_id],
        )

    @staticmethod
    def _require_destination(target_table):
        if target_table not in DESTINATIONS:
            raise ValueError("Unknown destination: {0}".format(target_table))
