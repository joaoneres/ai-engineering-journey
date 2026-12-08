from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = ("id", "unit_code", "region")


def run(database_path):
    section("List units")
    found = list_records(database_path, "units")
    if not found:
        warning("No units found.")
        return
    console.print(grid("Units", found, COLUMNS))
