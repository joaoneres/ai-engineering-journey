from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = (
    "id",
    "occurrence_id",
    "collection_id",
    "delivery_id",
    "type",
    "severity",
    "resolution_status",
    "timestamp",
)


def run(database_path):
    section("List occurrences")
    found = list_records(database_path, "occurrences")
    if not found:
        warning("No occurrences found.")
        return
    console.print(grid("Occurrences", found, COLUMNS))
