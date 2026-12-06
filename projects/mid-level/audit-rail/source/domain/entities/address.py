from dataclasses import dataclass
from typing import Optional


@dataclass
class Address:
    id: Optional[int]
    street: str
    number: int
    complement: str
    neighborhood: str
    city: str
    state: str
    zip: str
    country: str

    def is_duplicate_of(self, other: "Address") -> bool:
        """True when zip, country, and number match the unique address key."""
        return (
            self.zip == other.zip
            and self.country == other.country
            and self.number == other.number
        )
