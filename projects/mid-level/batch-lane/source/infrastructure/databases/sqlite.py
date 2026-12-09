"""SQLite connection for simple-batch-lane and the migration runner."""

import sqlite3
from pathlib import Path

# SQL files in support/migrations/versions, in the order the tables depend on each other.
MIGRATIONS = (
    "001_clients.sql",
    "002_collections.sql",
    "003_deliveries.sql",
    "004_occurrences.sql",
    "005_raw_intake.sql",
    "006_raw_intake_queue.sql",
    "007_run_log.sql",
    "008_run_log_stage.sql",
    "009_units.sql",
    "010_daily_operations.sql",
    "011_run_log_metrics.sql",
    "012_source_checkpoint.sql",
    "013_late_arrival.sql",
    "014_deduplicated_status.sql",
    "015_logical_delete.sql",
    "016_lineage.sql",
    "017_change_audit.sql",
    "018_drivers_routes_tickets.sql",
)

# Lookups use the business code. Foreign keys use the integer id.
TABLES = {
    "clients": "client_code",
    "units": "unit_code",
    "drivers": "driver_code",
    "collections": "collection_code",
    "tickets": "ticket_code",
    "deliveries": "delivery_id",
    "routes": "route_code",
    "occurrences": "occurrence_id",
    "raw_intake": "id",
    "run_log": "id",
    "daily_operations": "id",
}


def migrations_directory():
    """Directory of the SQL migration files, resolved from the project root."""
    project_root = Path(__file__).resolve().parents[3]
    return project_root / "support" / "migrations" / "versions"


def default_database_path():
    """SQLite path used when the caller does not pass one."""
    return migrations_directory().parents[2] / "data" / "sqlite" / "lane.sqlite"


def default_consolidated_path():
    """Directory for the consolidated CSV files."""
    return migrations_directory().parents[2] / "data" / "consolidated"


def _statements(script):
    statements = []
    for part in script.split(";"):
        statement = part.strip()
        if statement:
            statements.append(statement)
    return statements


def apply_schema(connection):
    """Apply each migration not yet recorded in schema_migrations."""
    connection.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY)"
    )
    applied = {
        row[0]
        for row in connection.execute("SELECT name FROM schema_migrations")
    }
    directory = migrations_directory()
    for name in MIGRATIONS:
        if name in applied:
            continue
        for statement in _statements((directory / name).read_text()):
            connection.execute(statement)
        connection.execute(
            "INSERT INTO schema_migrations (name) VALUES (?)",
            [name],
        )
        connection.commit()


class ConnectionManager:
    """Open SQLite, apply the schema, and read or write one table at a time."""

    def __init__(self, database_path):
        self.database_path = database_path
        self._connection = None

    def connect(self):
        if self._connection is None:
            target = str(self.database_path)
            # A file: URI keeps the shared in-memory database used by the tests.
            if target.startswith("file:"):
                self._connection = sqlite3.connect(target, uri=True, timeout=30)
            else:
                Path(target).parent.mkdir(parents=True, exist_ok=True)
                self._connection = sqlite3.connect(target, timeout=30)
                self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
            self._connection.execute("PRAGMA busy_timeout=30000")
        return self._connection

    def execute(self, statement, parameters=None):
        """Run one SQL statement and return the cursor."""
        self.connect()
        if parameters is None:
            return self._connection.execute(statement)
        return self._connection.execute(statement, parameters)

    def query(self, statement, parameters=None):
        """Read rows and return each one as a dictionary."""
        cursor = self.execute(statement, parameters)
        return [dict(row) for row in cursor.fetchall()]

    def commit(self):
        """Commit the open transaction."""
        self.connect()
        self._connection.commit()

    def rollback(self):
        """Roll back the open transaction when a connection exists."""
        if self._connection is not None:
            self._connection.rollback()

    def close(self):
        """Close the connection."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def initialize(self):
        """Apply the schema and close the connection."""
        self.connect()
        try:
            apply_schema(self._connection)
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise
        finally:
            self.close()

    def insert(self, table, values):
        """Insert one row into a known table and commit."""
        self._require_table(table)
        columns = list(values)
        self._require_columns(columns)
        placeholders = ", ".join(["?"] * len(columns))
        column_list = ", ".join(columns)
        sql = "INSERT INTO {0} ({1}) VALUES ({2})".format(table, column_list, placeholders)
        try:
            self.execute(sql, [values[column] for column in columns])
            self._connection.commit()
        finally:
            self.close()

    def get(self, table, key):
        """Fetch one row by its primary key."""
        primary_key = self._require_table(table)
        sql = "SELECT * FROM {0} WHERE {1} = ?".format(table, primary_key)
        try:
            row = self.execute(sql, [key]).fetchone()
            if row is None:
                return None
            return dict(row)
        finally:
            self.close()

    def list_rows(self, table):
        """List the table rows, ordered by the primary key."""
        primary_key = self._require_table(table)
        sql = "SELECT * FROM {0} ORDER BY {1}".format(table, primary_key)
        try:
            rows = self.execute(sql).fetchall()
            return [dict(row) for row in rows]
        finally:
            self.close()

    def update(self, table, key, values):
        """Update one row by its primary key and commit."""
        primary_key = self._require_table(table)
        columns = list(values)
        self._require_columns(columns)
        assignments = ", ".join("{0} = ?".format(column) for column in columns)
        sql = "UPDATE {0} SET {1} WHERE {2} = ?".format(table, assignments, primary_key)
        parameters = [values[column] for column in columns]
        parameters.append(key)
        try:
            self.execute(sql, parameters)
            self._connection.commit()
        finally:
            self.close()

    def delete(self, table, key):
        """Delete one row by its primary key and commit."""
        primary_key = self._require_table(table)
        sql = "DELETE FROM {0} WHERE {1} = ?".format(table, primary_key)
        try:
            self.execute(sql, [key])
            self._connection.commit()
        finally:
            self.close()

    def _require_table(self, table):
        if table not in TABLES:
            raise ValueError("Unknown table: {0}".format(table))
        return TABLES[table]

    def _require_columns(self, columns):
        for column in columns:
            if not column.replace("_", "").isalnum():
                raise ValueError("Invalid column: {0}".format(column))
