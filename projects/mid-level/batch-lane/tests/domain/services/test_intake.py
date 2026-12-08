"""Tests row acceptance and the wait calculation."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from domain.exceptions import ValidationError
from domain.services.clock import format_utc
from domain.services.intake import accept
from domain.services.intake import schedule_retry


CLIENT = {
    "client_code": "CL-1",
    "name": "North Market",
    "segment": "retail",
    "city": "Manaus",
    "state": "AM",
    "region": "North",
    "active": "true",
}


class Records(object):
    def find_id(self, table, code):
        return None


def test_a_complete_row_is_accepted():
    """A complete row becomes the destination record."""
    record = accept(Records(), {
        "target_table": "clients",
        "raw_payload": json.dumps(CLIENT),
    })
    assert record.table == "clients"
    assert record.values["client_code"] == "CL-1"
    assert record.values["active"] == 1


def test_a_missing_field_is_rejected():
    """An empty required field raises a validation error."""
    payload = dict(CLIENT)
    payload["name"] = ""
    with pytest.raises(ValidationError, match="missing field: name"):
        accept(Records(), {
            "target_table": "clients",
            "raw_payload": json.dumps(payload),
        })


def test_retry_waits_five_minutes_times_the_new_attempt():
    """The wait is five minutes times the new attempt."""
    now = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
    attempt, when = schedule_retry(now, 0)
    assert attempt == 1
    assert when == format_utc(now + timedelta(minutes=5))
    attempt, when = schedule_retry(now, 2)
    assert attempt == 3
    assert when == format_utc(now + timedelta(minutes=15))
