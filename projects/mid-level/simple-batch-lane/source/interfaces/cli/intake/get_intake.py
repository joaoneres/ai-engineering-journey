from interfaces.cli.records import choose
from application.queries.browse import list_intake
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get intake row")
    found = list_intake(database_path)
    chosen = choose(
        "Intake row",
        found,
        lambda row: "{id} {table} {status}".format(
            id=row["id"],
            table=row["target_table"],
            status=row["status"],
        ),
    )
    console.print(detail("Intake row", chosen))
