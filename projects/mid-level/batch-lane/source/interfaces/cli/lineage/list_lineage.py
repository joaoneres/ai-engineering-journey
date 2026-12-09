from application.queries.browse import list_lineage
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = (
    "target_table",
    "code",
    "source_name",
    "stages",
    "destination",
    "execution_version",
)


def run(database_path):
    section("List lineage")
    found = list_lineage(database_path)
    if not found:
        warning("No lineage rows found.")
        return
    console.print(grid("Lineage", found, COLUMNS))
