from interfaces.cli.records import choose
from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get client")
    found = rows(database_path, "SELECT * FROM clients ORDER BY id")
    chosen = choose(
        "Client",
        found,
        lambda row: "{code} {name}".format(code=row["client_code"], name=row["name"]),
    )
    console.print(detail("Client", chosen))
