"""SQLite persistence for pickups. The service sees only the repository contract."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from domain.pickup import Pickup
from domain.values import PickupScope, PickupStatus, Urgency

_FILTER_COLUMNS = {
    "status",
    "city",
    "urgency",
    "cargo_type",
    "origin",
    "destination",
}


class SqlitePickupRepository:
    """Stores pickup state. It does not change status and it does not publish events."""

    def __init__(self, database_path: str) -> None:
        self._path = database_path
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        self._create_table()

    def add(self, pickup: Pickup) -> Pickup:
        """Insert the pickup and assign the generated id."""
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO pickups (
                    origin, destination, cargo_type, urgency, city, country, scope,
                    status, priority, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                self._row_values(pickup),
            )
            pickup.assign_id(int(cursor.lastrowid))
        return pickup

    def list_all(self) -> list[Pickup]:
        """Return every pickup, oldest id first."""
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM pickups ORDER BY id").fetchall()
        return [self._to_pickup(row) for row in rows]

    def filter_by(self, field: str, value: str) -> list[Pickup]:
        """Return pickups whose allowed column matches value."""
        if field not in _FILTER_COLUMNS:
            allowed = ", ".join(sorted(_FILTER_COLUMNS))
            raise ValueError(f"Invalid filter. Use: {allowed}.")
        query = f"SELECT * FROM pickups WHERE {field} = ? ORDER BY id"
        with self._connect() as connection:
            rows = connection.execute(query, (value,)).fetchall()
        return [self._to_pickup(row) for row in rows]

    def get(self, pickup_id: int) -> Pickup | None:
        """Return one pickup, or None."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM pickups WHERE id = ?",
                (pickup_id,),
            ).fetchone()
        if row is None:
            return None
        return self._to_pickup(row)

    def save(self, pickup: Pickup) -> None:
        """Write the aggregate's current status. The aggregate already accepted the change."""
        if pickup.id is None:
            raise ValueError("Cannot save a pickup before it has an id.")
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE pickups SET status = ? WHERE id = ?",
                (pickup.status.value, pickup.id),
            )
            if cursor.rowcount == 0:
                raise LookupError(f"Pickup {pickup.id} was not found.")

    def delete(self, pickup_id: int) -> bool:
        """Remove a pickup. False when the id does not exist."""
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM pickups WHERE id = ?", (pickup_id,))
            return cursor.rowcount > 0

    def count_by_status(self) -> dict[PickupStatus, int]:
        """Return a count for every known status, including zeros."""
        counts = {status: 0 for status in PickupStatus}
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT status, COUNT(*) AS total FROM pickups GROUP BY status"
            ).fetchall()
        for row in rows:
            counts[PickupStatus.parse(row["status"])] = int(row["total"])
        return counts

    def _create_table(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS pickups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    origin TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    cargo_type TEXT NOT NULL,
                    urgency TEXT NOT NULL,
                    city TEXT NOT NULL,
                    country TEXT NOT NULL DEFAULT '',
                    scope TEXT NOT NULL DEFAULT 'national',
                    status TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._ensure_columns(connection)

    def _ensure_columns(self, connection: sqlite3.Connection) -> None:
        """Add columns introduced after the first schema."""
        present = {row[1] for row in connection.execute("PRAGMA table_info(pickups)")}
        if "country" not in present:
            connection.execute("ALTER TABLE pickups ADD COLUMN country TEXT NOT NULL DEFAULT ''")
        if "scope" not in present:
            connection.execute(
                "ALTER TABLE pickups ADD COLUMN scope TEXT NOT NULL DEFAULT 'national'"
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self._path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _row_values(self, pickup: Pickup) -> tuple:
        return (
            pickup.origin,
            pickup.destination,
            pickup.cargo_type,
            pickup.urgency.value,
            pickup.city,
            pickup.country,
            pickup.scope.value,
            pickup.status.value,
            pickup.priority,
            pickup.created_at.isoformat(timespec="seconds"),
        )

    def _to_pickup(self, row: sqlite3.Row) -> Pickup:
        return Pickup.reconstitute(
            origin=row["origin"],
            destination=row["destination"],
            cargo_type=row["cargo_type"],
            urgency=Urgency.parse(row["urgency"]),
            city=row["city"],
            country=row["country"],
            scope=PickupScope.parse(row["scope"]),
            status=PickupStatus.parse(row["status"]),
            priority=int(row["priority"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            pickup_id=int(row["id"]),
        )
