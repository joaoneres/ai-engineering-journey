class DomainError(Exception):
    """A business rule the terminal can print."""


class RefundInvalid(DomainError):
    pass


class AuditWriteError(DomainError):
    pass
