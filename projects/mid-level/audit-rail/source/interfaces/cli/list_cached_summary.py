from rich.table import Table

from application.use_cases.summary.cached_summary import CachedSummaryUseCase
from interfaces.cli.style import TITLE
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import success


def run(unit_of_work):
    section("Cached summary")
    summary, from_cache = CachedSummaryUseCase(unit_of_work).execute()
    console.print(_summary_table(summary))
    if from_cache:
        success("Loaded from cache.")
        return
    success("Computed and stored for 30 minutes.")


def _summary_table(summary):
    table = Table(
        title="Summary",
        header_style="bold {0}".format(TITLE),
        border_style=TITLE,
        title_style="bold {0}".format(TITLE),
        padding=(0, 1),
    )
    table.add_column("metric")
    table.add_column("value", justify="right")
    table.add_row("Deliveries", str(summary["deliveries"]))
    table.add_row("Payments", str(summary["payments"]))
    table.add_row("Paid amount", _money(summary["paid_amount_cents"]))
    table.add_row("Refunds", str(summary["refunds"]))
    by_status = summary["payments_by_status"]
    table.add_row("Paid", str(by_status["paid"]))
    table.add_row("Pending", str(by_status["pending"]))
    table.add_row("Refunded", str(by_status["refunded"]))
    return table


def _money(cents):
    return "BRL {amount:.2f}".format(amount=cents / 100.0)
