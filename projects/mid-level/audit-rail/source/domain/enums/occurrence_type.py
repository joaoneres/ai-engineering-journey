from enum import Enum


class OccurrenceType(str, Enum):
    DELAY = "delay"
    DAMAGE = "damage"
    INCOMPLETE = "incomplete"
    LOSS = "loss"
