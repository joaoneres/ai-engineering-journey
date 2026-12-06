from domain.exceptions.validation_error import ValidationError
from interfaces.cli.style import select


def choose_id(unit_of_work, message, load, label):
    with unit_of_work as current:
        rows = load(current)
    if not rows:
        raise ValidationError("There is nothing to choose.")
    options = {}
    for row in rows:
        options[label(row)] = row.id
    return options[select(message, list(options))]
