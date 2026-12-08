from interfaces.cli.records import choose
from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get unit")
    found = list_records(database_path, "units")
    chosen = choose(
        "Unit",
        found,
        lambda row: "{code} {region}".format(code=row["unit_code"], region=row["region"]),
    )
    console.print(detail("Unit", chosen))
