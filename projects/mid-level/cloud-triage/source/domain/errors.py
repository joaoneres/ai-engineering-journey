class DomainError(Exception):
    """Base class for errors the application knows how to answer."""


class InvalidInput(DomainError):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


class NotFound(DomainError):
    pass


class Conflict(DomainError):
    pass


class Cooldown(DomainError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(f"try again in {retry_after_seconds} s")
        self.retry_after_seconds = retry_after_seconds


class InvalidTransition(DomainError):
    pass


class ServiceUnavailable(DomainError):
    """The queue or the database is down."""


class ModelCallError(DomainError):
    """A call to a language or embedding model failed.

    `temporary` errors (timeout, rate limit, 5xx, connection) are retried.
    The others (invalid output, rejected request) end the request in `error`.
    `code` is the short code stored in `requests.error_code`.
    """

    def __init__(
        self,
        code: str,
        *,
        temporary: bool,
        detail: str = "",
        record: "object | None" = None,
    ) -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.temporary = temporary
        self.detail = detail
        # What the adapter knows about the failed call (model, input, latency),
        # so the application can still write the `inferences` row.
        self.record = record
