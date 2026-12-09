"""Let this test package also import the export writers under source/."""

from pathlib import Path

__path__.append(
    str(
        Path(__file__).resolve().parents[4]
        / "source"
        / "infrastructure"
        / "factories"
        / "exports"
    )
)

from .factory import export_writer
from .factory import export_writers

__all__ = ["export_writer", "export_writers"]
