from interfaces.cli.style import TITLE
from interfaces.cli.style import table

_STATUS = {
    "pending": "yellow",
    "valid": "green",
    "rejected": "red",
}


def grid(title, records, columns):
    view = table(title)
    for column in columns:
        justify = "right" if column in ("id", "attempt_count", "rows_read", "rows_written", "rows_rejected") else "left"
        style = TITLE if column == "id" else None
        view.add_column(column, justify=justify, style=style)
    for record in records:
        view.add_row(*[_cell(column, record.get(column), limit=48) for column in columns])
    return view


def detail(title, record):
    view = table(title)
    view.add_column("field", style=TITLE)
    view.add_column("value")
    for key, value in record.items():
        view.add_row(key, _cell(key, value, limit=None))
    return view


def _cell(column, value, limit):
    if value is None or value == "":
        return "—"
    text = str(value)
    if column == "status":
        color = _STATUS.get(text, "white")
        return "[{color}]{text}[/{color}]".format(color=color, text=text)
    if limit is not None and len(text) > limit:
        return text[: limit - 3] + "..."
    return text
