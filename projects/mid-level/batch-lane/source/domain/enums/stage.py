from enum import Enum


class Stage(str, Enum):
    QUEUE_PASS = "queue_pass"
    SYNC = "sync"
    VALIDATION = "validation"
    TRANSFORMATION = "transformation"
    LOAD = "load"
    CONSOLIDATED = "consolidated"
