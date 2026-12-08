from domain.exceptions import ValidationError
from interfaces.cli.style import select


def choose(message, found, label):
    if not found:
        raise ValidationError("There is nothing to choose.")
    options = {}
    for row in found:
        options[label(row)] = row
    return options[select(message, list(options))]
