from dataclasses import dataclass


@dataclass
class Customer:
    id: int
    full_name: str
    email: str
    phone: str
    age: int
    document: str
