from enum import Enum


class Currency(str, Enum):
    BRL = "BRL"
    USD = "USD"
    ARS = "ARS"
    EUR = "EUR"
