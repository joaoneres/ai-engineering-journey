import questionary
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule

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
        ("instruction", "fg:#808080"),
    ]
)


def section(text):
    console.print()
    console.print(Panel(text, border_style=TITLE, padding=(0, 2)))
    console.print()


def separator():
    console.print(Rule(style=TITLE))


def success(message):
    console.print(message, style=SUCCESS)


def error(message):
    console.print(message, style=ERROR)


def warning(message):
    console.print(message, style=WARNING)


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
