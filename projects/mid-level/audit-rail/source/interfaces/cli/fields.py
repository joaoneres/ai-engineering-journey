from datetime import datetime

from domain.exceptions.validation_error import ValidationError
from interfaces.cli.style import ask


def positive_int(message):
    number = _whole_number(message)
    if number < 1:
        raise ValidationError("Enter a valid positive integer.")
    return number


def whole_number(message):
    return _whole_number(message)


def required_text(message):
    value = ask(message)
    if not value:
        raise ValidationError("This field is required.")
    return value


def text(message, default=""):
    return ask(message, default)


def date_time(message):
    parsed = _parse_date(ask(message))
    if parsed is None:
        raise ValidationError("Enter a date as YYYY-MM-DD or YYYY-MM-DD HH:MM.")
    return parsed


def optional_date_time(message):
    value = ask(message)
    if not value:
        return None
    parsed = _parse_date(value)
    if parsed is None:
        raise ValidationError("Enter a date as YYYY-MM-DD or YYYY-MM-DD HH:MM.")
    return parsed


def _whole_number(message):
    value = ask(message)
    if not value.isdigit():
        raise ValidationError("Enter a valid whole number.")
    return int(value)


def _parse_date(value):
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None
