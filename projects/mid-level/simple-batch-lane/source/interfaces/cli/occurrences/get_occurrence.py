from interfaces.cli.records import choose
from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get occurrence")
    found = rows(database_path, "SELECT * FROM occurrences ORDER BY id")
    chosen = choose(
        "Occurrence",
        found,
        lambda row: "{code} {kind}".format(code=row["occurrence_id"], kind=row["type"]),
    )
    console.print(detail("Occurrence", chosen))
