from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = (
    "id",
    "delivery_id",
    "collection_id",
    "client_id",
    "region",
    "unit",
    "unit_id",
    "final_status",
    "late",
    "success",
)


def run(database_path):
    section("List deliveries")
    found = rows(database_path, "SELECT * FROM deliveries ORDER BY id")
    if not found:
        warning("No deliveries found.")
        return
    console.print(grid("Deliveries", found, COLUMNS))
