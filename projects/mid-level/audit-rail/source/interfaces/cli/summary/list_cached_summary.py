from application.use_cases.summary.cached_summary import CachedSummaryUseCase
from interfaces.cli.style import console
from interfaces.cli.style import money
from interfaces.cli.style import section
from interfaces.cli.style import success
from interfaces.cli.style import table


def run(unit_of_work):
    section("Cached summary")
    summary, from_cache = CachedSummaryUseCase(unit_of_work).execute()
    console.print(_summary_table(summary))
    if from_cache:
        success("Loaded from cache.")
        return
    success("Calculated and stored for 30 minutes.")


def _summary_table(summary):
    grid = table("Summary")
    grid.add_column("metric")
    grid.add_column("value", justify="right")
    grid.add_row("Deliveries", str(summary["deliveries"]))
    grid.add_row("Payments", str(summary["payments"]))
    grid.add_row("Paid amount", money("BRL", summary["paid_amount_cents"]))
    grid.add_row("Refunds", str(summary["refunds"]))
    by_status = summary["payments_by_status"]
    grid.add_row("Paid", str(by_status["paid"]))
    grid.add_row("Pending", str(by_status["pending"]))
    grid.add_row("Refunded", str(by_status["refunded"]))
    return grid
