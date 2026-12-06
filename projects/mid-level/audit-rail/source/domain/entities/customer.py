from dataclasses import dataclass
from typing import Optional


@dataclass
class Customer:
    id: Optional[int]
    full_name: str
    email: str
    phone: str
    age: int
    document: str
