"""Suite fixtures: in-memory database with schema, queries, and an output directory."""

import sqlite3
import uuid

import pytest

from infrastructure.databases.sqlite import ConnectionManager


@pytest.fixture
def database():
    """In-memory SQLite with the schema applied, kept alive for the test."""
    uri = "file:lane-{0}?mode=memory&cache=shared".format(uuid.uuid4().hex)
    holder = sqlite3.connect(uri, uri=True)
    manager = ConnectionManager(uri)
    manager.initialize()
    yield uri
    holder.close()


@pytest.fixture
def rows(database):
    """Return a function that reads rows from the test database."""
    def query(statement):
        manager = ConnectionManager(database)
        try:
            return manager.query(statement)
        finally:
            manager.close()

    return query


@pytest.fixture
def write(database):
    """Return a function that runs a write statement and commits."""
    def execute(statement):
        manager = ConnectionManager(database)
        try:
            manager.execute(statement)
            manager.commit()
        finally:
            manager.close()

    return execute


@pytest.fixture
def counts(rows):
    """Return the row counts of the operational tables."""
    def count():
        return {
            name: rows("SELECT COUNT(*) AS count FROM {0}".format(name))[0]["count"]
            for name in (
                "clients",
                "units",
                "drivers",
                "collections",
                "tickets",
                "deliveries",
                "routes",
                "occurrences",
            )
        }

    return count


@pytest.fixture
def output_dir(tmp_path):
    """Temporary directory where the consolidated output writes its CSV files."""
    return tmp_path / "consolidated"
