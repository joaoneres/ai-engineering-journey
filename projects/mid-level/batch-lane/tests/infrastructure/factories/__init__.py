"""Let this test package also import the factories under source/."""

from pathlib import Path

__path__.append(
    str(Path(__file__).resolve().parents[3] / "source" / "infrastructure" / "factories")
)

from .sources.factory import source_connector

__all__ = ["source_connector"]
