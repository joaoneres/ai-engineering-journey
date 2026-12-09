from enum import Enum


class Change(str, Enum):
    INSERT = "insert"
    UPDATE = "update"
    DELETE = "delete"
