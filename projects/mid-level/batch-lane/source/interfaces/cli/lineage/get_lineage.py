from application.queries.browse import list_lineage
from interfaces.cli.records import choose
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get lineage")
    found = list_lineage(database_path)
    chosen = choose(
        "Record",
        found,
        lambda row: "{table} {code}".format(
            table=row["target_table"],
            code=row["code"],
        ),
    )
    console.print(detail("Lineage", chosen))
