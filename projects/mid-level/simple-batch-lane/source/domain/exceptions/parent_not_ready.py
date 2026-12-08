from domain.exceptions.base import DomainError


class ParentNotReady(DomainError):
    """A parent business code is not in the store yet. The row waits."""
