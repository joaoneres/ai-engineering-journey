from typing import Protocol


class ExportWriter(Protocol):
    """Write the processed daily rows in one output format."""

    name = ""

    def write(self, output_directory, detail, version, drop_dates=None):
        """Persist the detail lines for this load and remove empty dates."""
        ...
