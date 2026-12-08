"""Tests that a file outside the accepted formats is refused."""

from pathlib import Path

import pytest

from application.use_cases.attach_file import attach_file
from domain.exceptions import FileRefusal


def test_bad_extension_inserts_nothing(tmp_path):
    """A refused extension does not create the database file."""
    database = str(tmp_path / "lane.sqlite")
    refused = tmp_path / "notes.txt"
    refused.write_text("hello")
    with pytest.raises(FileRefusal):
        attach_file(database, str(refused), "clients")
    assert not Path(database).exists()
