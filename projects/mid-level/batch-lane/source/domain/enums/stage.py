from enum import Enum


class Stage(str, Enum):
    QUEUE_PASS = "queue_pass"
    SYNC = "sync"
    CONSOLIDATED = "consolidated"
