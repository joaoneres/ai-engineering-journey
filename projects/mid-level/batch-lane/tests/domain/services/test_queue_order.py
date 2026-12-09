"""Tests that the queue order follows DESTINATIONS."""

from domain.services.catalog import DESTINATIONS
from domain.services.catalog import queue_order_sql
from domain.services.catalog import queue_rank


def test_queue_order_sql_lists_every_destination_in_rank():
    sql = queue_order_sql()
    for index, table in enumerate(DESTINATIONS):
        assert "WHEN '{0}' THEN {1}".format(table, index) in sql
        assert queue_rank(table) == index
    assert "ELSE {0}".format(len(DESTINATIONS)) in sql
    assert sql.endswith("ingested_at DESC")
