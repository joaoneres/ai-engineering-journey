from application.queries.browse import list_records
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
    found = list_records(database_path, "collections")
    if not found:
        warning("No collections found.")
        return
    console.print(grid("Collections", found, COLUMNS))
