from application.use_cases.summary.cached_summary import CachedSummaryUseCase
from interfaces.cli.style import section
from interfaces.cli.style import success


def run(unit_of_work):
    section("Cached summary")
    key = CachedSummaryUseCase(unit_of_work).execute()
    success("Summary stored in cache under {0} for 30 minutes.".format(key))
