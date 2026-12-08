from application.queries.browse import list_records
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
    found = list_records(database_path, "deliveries")
    if not found:
        warning("No deliveries found.")
        return
    console.print(grid("Deliveries", found, COLUMNS))
