from interfaces.cli.records import choose
from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get route")
    found = list_records(database_path, "routes")
    chosen = choose(
        "Route",
        found,
        lambda row: "{code} {unit}".format(code=row["route_code"], unit=row["unit"]),
    )
    console.print(detail("Route", chosen))
