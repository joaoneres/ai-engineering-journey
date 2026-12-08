"""Let this test package also import the interfaces under source/."""

from pathlib import Path

__path__.append(str(Path(__file__).resolve().parents[2] / "source" / "interfaces"))
