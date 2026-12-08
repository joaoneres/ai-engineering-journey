from domain.exceptions.base import DomainError


class NotFound(DomainError):
    """The requested record is not in the store."""
