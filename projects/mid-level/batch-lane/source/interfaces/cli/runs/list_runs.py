from application.queries.browse import list_runs
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = (
    "id",
    "execution_version",
    "stage",
    "status",
    "duration_ms",
    "rows_read",
    "rows_written",
    "rows_inserted",
    "rows_updated",
    "rows_rejected",
    "rows_deduplicated",
    "rows_delayed",
    "started_at",
    "finished_at",
)


def run(database_path):
    section("Run log")
    found = list_runs(database_path)
    if not found:
        warning("No runs found.")
        return
    console.print(grid("Runs", found, COLUMNS))
