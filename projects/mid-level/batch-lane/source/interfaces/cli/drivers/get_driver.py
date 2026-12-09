from interfaces.cli.records import choose
from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get driver")
    found = list_records(database_path, "drivers")
    chosen = choose(
        "Driver",
        found,
        lambda row: "{code} {region}".format(code=row["driver_code"], region=row["region"]),
    )
    console.print(detail("Driver", chosen))
