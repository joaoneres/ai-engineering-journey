from interfaces.cli.store import rows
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
    "rows_rejected",
    "started_at",
    "finished_at",
)


def run(database_path):
    section("Run log")
    found = rows(database_path, "SELECT * FROM run_log ORDER BY id")
    if not found:
        warning("No runs found.")
        return
    console.print(grid("Runs", found, COLUMNS))
