from application.queries.browse import list_change_audit
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = (
    "target_table",
    "code",
    "field",
    "before_value",
    "after_value",
    "change",
    "source_name",
    "execution_version",
)


def run(database_path):
    section("List change audit")
    found = list_change_audit(database_path)
    if not found:
        warning("No change audit rows found.")
        return
    console.print(grid("Change audit", found, COLUMNS))
