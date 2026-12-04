from dataclasses import dataclass


@dataclass
class Driver:
    id: int
    full_name: str
    phone: str
    document: str
