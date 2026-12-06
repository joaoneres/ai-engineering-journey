from domain.exceptions.validation_error import ValidationError


def parse_enum(enum_type, value):
    if isinstance(value, enum_type):
        return value
    try:
        return enum_type(value)
    except ValueError:
        allowed = ", ".join(item.value for item in enum_type)
        raise ValidationError(
            "{name} must be one of: {allowed}.".format(
                name=enum_type.__name__,
                allowed=allowed,
            )
        )
