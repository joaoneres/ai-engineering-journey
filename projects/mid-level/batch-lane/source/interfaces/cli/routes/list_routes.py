from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = ("id", "route_code", "region", "unit", "driver_code")


def run(database_path):
    section("List routes")
    found = list_records(database_path, "routes")
    if not found:
        warning("No routes found.")
        return
    console.print(grid("Routes", found, COLUMNS))
