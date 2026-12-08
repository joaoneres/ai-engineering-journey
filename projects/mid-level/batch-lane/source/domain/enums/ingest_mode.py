from enum import Enum


class IngestMode(str, Enum):
    BATCH = "batch"
    INCREMENTAL = "incremental"
