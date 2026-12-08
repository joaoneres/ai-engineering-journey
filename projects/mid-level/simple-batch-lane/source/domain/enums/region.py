from enum import Enum


class Region(str, Enum):
    NORTH = "North"
    NORTHEAST = "Northeast"
    CENTRAL_WEST = "Central-West"
    SOUTHEAST = "Southeast"
    SOUTH = "South"
