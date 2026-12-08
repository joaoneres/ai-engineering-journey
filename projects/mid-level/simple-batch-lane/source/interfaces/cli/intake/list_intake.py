from interfaces.cli.store import rows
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
    status = select("Status", ["All", "pending", "valid", "rejected"])
    if status == "All":
        found = rows(database_path, "SELECT * FROM raw_intake ORDER BY id")
    else:
        found = rows(
            database_path,
            "SELECT * FROM raw_intake WHERE status = ? ORDER BY id",
            [status],
        )
    if not found:
        warning("No intake rows found.")
        return
    console.print(grid("Intake", found, COLUMNS))
