from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = ("id", "driver_code", "region")


def run(database_path):
    section("List drivers")
    found = list_records(database_path, "drivers")
    if not found:
        warning("No drivers found.")
        return
    console.print(grid("Drivers", found, COLUMNS))
