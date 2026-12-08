from enum import Enum


class Stage(str, Enum):
    QUEUE_PASS = "queue_pass"
    CONSOLIDATED = "consolidated"
