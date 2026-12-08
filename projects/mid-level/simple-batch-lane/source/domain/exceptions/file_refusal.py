from domain.exceptions.base import DomainError


class FileRefusal(DomainError):
    """The attached file never enters raw_intake."""

    def __init__(self, reason):
        super(FileRefusal, self).__init__(reason)
        self.reason = reason
