from enum import Enum


class SourceFormat(str, Enum):
    CSV = "csv"
    JSON = "json"
    PARQUET = "parquet"

    @classmethod
    def from_suffix(cls, suffix):
        try:
            return cls(suffix.lower().lstrip("."))
        except ValueError:
            return None

    @classmethod
    def accepted_label(cls):
        names = [item.value for item in cls]
        return "{0}, or {1}".format(", ".join(names[:-1]), names[-1])
