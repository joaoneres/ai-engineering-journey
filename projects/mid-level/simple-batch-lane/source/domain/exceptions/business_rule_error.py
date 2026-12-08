from domain.exceptions.base import DomainError


class BusinessRuleError(DomainError):
    """The record is well formed and a domain rule still refuses it."""
