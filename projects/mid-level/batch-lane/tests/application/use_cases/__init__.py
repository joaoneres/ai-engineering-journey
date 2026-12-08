"""Let this test package also import the use cases under source/."""

from pathlib import Path

__path__.append(str(Path(__file__).resolve().parents[3] / "source" / "application" / "use_cases"))
