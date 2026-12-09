from enum import Enum


class ExportFormat(str, Enum):
    CSV = "csv"
    PARQUET = "parquet"

    @classmethod
    def accepted_label(cls):
        names = [item.value for item in cls]
        return "{0}, or {1}".format(", ".join(names[:-1]), names[-1])
