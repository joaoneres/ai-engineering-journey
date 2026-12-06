from datetime import datetime

from domain.exceptions.validation_error import ValidationError


def require_id(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValidationError("{0} must be a positive integer.".format(name))


def require_whole_number(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError("{0} must be a whole number.".format(name))


def require_datetime(value, name):
    if not isinstance(value, datetime):
        raise ValidationError("{0} must be a date.".format(name))
    return value


def require_text(value, name, limit=None):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("{0} is required.".format(name))
    text = value.strip()
    if limit is not None and len(text) > limit:
        raise ValidationError(
            "{0} must be at most {1} characters.".format(name, limit)
        )
    return text
