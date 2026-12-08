from domain.exceptions import NotFound
from interfaces.cli.style import select


def choose(message, found, label):
    if not found:
        raise NotFound("There is nothing to choose.")
    options = {}
    for row in found:
        options[label(row)] = row
    return options[select(message, list(options))]
