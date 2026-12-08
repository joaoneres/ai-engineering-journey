from interfaces.cli.records import choose
from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get delivery")
    found = rows(database_path, "SELECT * FROM deliveries ORDER BY id")
    chosen = choose(
        "Delivery",
        found,
        lambda row: "{code} {status}".format(code=row["delivery_id"], status=row["final_status"]),
    )
    console.print(detail("Delivery", chosen))
