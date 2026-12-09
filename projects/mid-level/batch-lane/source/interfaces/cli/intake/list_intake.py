from application.queries.browse import list_intake
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = (
    "id",
    "target_table",
    "status",
    "attempt_count",
    "source_format",
    "source_file",
    "rejection_reason",
)


def run(database_path):
    section("List intake rows")
    status = select("Status", ["All", "pending", "valid", "rejected", "deduplicated"])
    if status == "All":
        found = list_intake(database_path)
    else:
        found = list_intake(database_path, status)
    if not found:
        warning("No intake rows found.")
        return
    console.print(grid("Intake", found, COLUMNS))
