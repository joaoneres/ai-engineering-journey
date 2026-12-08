from interfaces.cli.records import choose
from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get unit")
    found = rows(database_path, "SELECT * FROM units ORDER BY id")
    chosen = choose(
        "Unit",
        found,
        lambda row: "{code} {region}".format(code=row["unit_code"], region=row["region"]),
    )
    console.print(detail("Unit", chosen))
