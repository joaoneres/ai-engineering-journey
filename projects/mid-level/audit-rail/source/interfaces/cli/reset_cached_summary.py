from application.use_cases.summary.reset_cached_summary import ResetCachedSummaryUseCase
from interfaces.cli.style import section
from interfaces.cli.style import success
from interfaces.cli.style import warning


def run(unit_of_work):
    section("Reset summary cache")
    removed = ResetCachedSummaryUseCase(unit_of_work).execute()
    if removed:
        success("Summary cache cleared.")
        return
    warning("Summary cache was already empty.")
