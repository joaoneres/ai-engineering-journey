from typing import Protocol


class SourceConnector(Protocol):
    """Read one origin. It returns raw records and does not validate them."""

    name = ""
    source_format = ""
    target_table = ""

    def read(self):
        """Return raw dictionaries from this origin."""
        ...

    def read_batches(self):
        """Return OriginSlice values, one per destination table in this origin."""
        ...
