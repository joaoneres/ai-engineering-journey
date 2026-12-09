from interfaces.cli.records import choose
from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get ticket")
    found = list_records(database_path, "tickets")
    chosen = choose(
        "Ticket",
        found,
        lambda row: "{code} {region}".format(code=row["ticket_code"], region=row["region"]),
    )
    console.print(detail("Ticket", chosen))
