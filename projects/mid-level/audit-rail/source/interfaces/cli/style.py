import questionary
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table

console = Console()

MARK = "›"
TITLE = "blue"
SUCCESS = "green"
ERROR = "red"
WARNING = "yellow"

PROMPT_STYLE = questionary.Style(
    [
        ("qmark", "fg:#5f87ff bold"),
        ("question", "bold"),
        ("answer", "fg:#5f87ff"),
        ("pointer", "fg:#5f87ff bold"),
        ("highlighted", "fg:#5f87ff bold"),
        ("selected", "fg:#00af5f"),
        ("separator", "fg:#5f87ff bold"),
        ("instruction", "fg:#808080"),
    ]
)


def table(title):
    return Table(
        title=title,
        header_style="bold {0}".format(TITLE),
        border_style=TITLE,
        title_style="bold {0}".format(TITLE),
        padding=(0, 1),
    )


def money(currency, cents):
    return "{currency} {amount:.2f}".format(currency=currency, amount=cents / 100.0)


def section(text):
    console.print()
    console.print(Panel(text, border_style=TITLE, padding=(0, 2)))
    console.print()


def separator():
    console.print(Rule(style=TITLE))


def success(message):
    console.print(message, style=SUCCESS)


def error(message):
    _notice(message, "Error", ERROR)


def warning(message):
    _notice(message, "Warning", WARNING)


def _notice(message, title, color):
    console.print()
    console.print(
        Panel(
            message,
            title=title,
            title_align="left",
            border_style=color,
            padding=(0, 2),
        )
    )
    console.print()


def select(message, choices):
    choice = questionary.select(
        message,
        choices=choices,
        qmark=MARK,
        pointer=MARK,
        style=PROMPT_STYLE,
    ).ask()
    if choice is None:
        raise KeyboardInterrupt
    return choice


def ask(message, default=""):
    value = questionary.text(
        message,
        default=default,
        qmark=MARK,
        style=PROMPT_STYLE,
    ).ask()
    if value is None:
        raise KeyboardInterrupt
    return value.strip()
