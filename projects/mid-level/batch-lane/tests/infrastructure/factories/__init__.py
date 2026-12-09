"""Let this test package also import the factories under source/."""

from pathlib import Path

__path__.append(
    str(Path(__file__).resolve().parents[3] / "source" / "infrastructure" / "factories")
)

from .exports.factory import export_writer
from .exports.factory import export_writers
from .sources.factory import source_connector

__all__ = ["export_writer", "export_writers", "source_connector"]
