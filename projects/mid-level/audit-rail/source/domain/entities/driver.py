from dataclasses import dataclass
from typing import Optional


@dataclass
class Driver:
    id: Optional[int]
    full_name: str
    phone: str
    document: str
