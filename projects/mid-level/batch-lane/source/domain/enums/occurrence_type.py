from enum import Enum


class OccurrenceType(str, Enum):
    ADDRESS = "address"
    CANCELLATION = "cancellation"
    DAMAGE = "damage"
    DELAY = "delay"
    VEHICLE = "vehicle"
    WEATHER = "weather"
