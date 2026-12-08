from interfaces.cli.records import choose
from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get occurrence")
    found = list_records(database_path, "occurrences")
    chosen = choose(
        "Occurrence",
        found,
        lambda row: "{code} {kind}".format(code=row["occurrence_id"], kind=row["type"]),
    )
    console.print(detail("Occurrence", chosen))
