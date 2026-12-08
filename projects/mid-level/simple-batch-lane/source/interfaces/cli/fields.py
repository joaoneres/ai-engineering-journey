from domain.exceptions import ValidationError
from interfaces.cli.style import ask


def required_text(message):
    value = ask(message)
    if not value:
        raise ValidationError("This field is required.")
    return value


def text(message, default=""):
    return ask(message, default)
