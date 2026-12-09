"""Tests that the newer item timestamp wins, then the later ingest."""

from domain.services.dedup import prefer


def _row(code, ingested_at, operation_date="2026-12-01"):
    return {
        "target_table": "collections",
        "ingested_at": ingested_at,
        "raw_payload": (
            '{{"collection_code": "{0}", "operation_date": "{1}"}}'.format(
                code, operation_date
            )
        ),
    }


def test_later_operation_date_wins():
    older = _row("COL-1", "2026-12-07T18:00:00+00:00", "2026-12-10")
    newer_ingest = _row("COL-1", "2026-12-07T19:00:00+00:00", "2026-12-01")
    assert prefer(older, newer_ingest) is True


def test_same_operation_date_later_ingest_wins():
    first = _row("COL-1", "2026-12-07T18:00:00+00:00")
    second = _row("COL-1", "2026-12-07T19:00:00+00:00")
    assert prefer(second, first) is True
    assert prefer(first, second) is False
