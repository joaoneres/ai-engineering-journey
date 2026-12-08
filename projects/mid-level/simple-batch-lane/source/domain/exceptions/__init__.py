class ValidationError(Exception):
    """The operator's answer cannot be used."""


class FileRefusal(Exception):
    """The attached file never enters raw_intake."""

    def __init__(self, reason):
        super(FileRefusal, self).__init__(reason)
        self.reason = reason
