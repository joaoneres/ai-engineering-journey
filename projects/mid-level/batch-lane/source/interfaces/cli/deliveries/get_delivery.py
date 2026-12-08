from interfaces.cli.records import choose
from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get delivery")
    found = list_records(database_path, "deliveries")
    chosen = choose(
        "Delivery",
        found,
        lambda row: "{code} {status}".format(code=row["delivery_id"], status=row["final_status"]),
    )
    console.print(detail("Delivery", chosen))
