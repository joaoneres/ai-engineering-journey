"""Let this test package also import the domain services under source/."""

from pathlib import Path

__path__.append(str(Path(__file__).resolve().parents[3] / "source" / "domain" / "services"))
