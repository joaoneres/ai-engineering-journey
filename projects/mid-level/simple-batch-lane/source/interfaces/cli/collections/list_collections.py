from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = (
    "id",
    "collection_code",
    "client_id",
    "region",
    "owner",
    "status",
    "operation_date",
)


def run(database_path):
    section("List collections")
    found = rows(database_path, "SELECT * FROM collections ORDER BY id")
    if not found:
        warning("No collections found.")
        return
    console.print(grid("Collections", found, COLUMNS))
