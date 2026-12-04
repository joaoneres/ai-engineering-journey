from dataclasses import dataclass


@dataclass
class Address:
    id: int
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
