"""Let this test package also import the source connectors under source/."""

from pathlib import Path

__path__.append(
    str(
        Path(__file__).resolve().parents[4]
        / "source"
        / "infrastructure"
        / "factories"
        / "sources"
    )
)
