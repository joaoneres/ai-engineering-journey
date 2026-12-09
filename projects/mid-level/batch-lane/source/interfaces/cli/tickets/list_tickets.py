from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = ("id", "ticket_code", "client_id", "region")


def run(database_path):
    section("List tickets")
    found = list_records(database_path, "tickets")
    if not found:
        warning("No tickets found.")
        return
    console.print(grid("Tickets", found, COLUMNS))
