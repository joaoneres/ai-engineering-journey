from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = ("id", "client_code", "name", "segment", "city", "state", "region", "active")


def run(database_path):
    section("List clients")
    found = rows(database_path, "SELECT * FROM clients ORDER BY id")
    if not found:
        warning("No clients found.")
        return
    console.print(grid("Clients", found, COLUMNS))
