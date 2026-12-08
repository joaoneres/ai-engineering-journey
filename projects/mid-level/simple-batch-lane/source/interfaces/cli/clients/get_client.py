from interfaces.cli.records import choose
from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get client")
    found = list_records(database_path, "clients")
    chosen = choose(
        "Client",
        found,
        lambda row: "{code} {name}".format(code=row["client_code"], name=row["name"]),
    )
    console.print(detail("Client", chosen))
