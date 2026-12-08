from domain.exceptions.base import DomainError


class ValidationError(DomainError):
    """The value is present and the type or the allowed set rejects it."""
