from enum import Enum


class RunStatus(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
