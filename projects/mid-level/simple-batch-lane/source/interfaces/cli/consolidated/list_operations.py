from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = (
    "operation_date",
    "record_type",
    "code",
    "client_code",
    "unit_code",
    "region",
    "status",
    "execution_version",
)


def run(database_path):
    section("List daily operations")
    found = rows(database_path, "SELECT * FROM daily_operations ORDER BY operation_date, id")
    if not found:
        warning("No daily operations found.")
        return
    console.print(grid("Daily operations", found, COLUMNS))
