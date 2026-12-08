from interfaces.cli.records import choose
from application.queries.browse import list_records
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get collection")
    found = list_records(database_path, "collections")
    chosen = choose(
        "Collection",
        found,
        lambda row: "{code} {status}".format(code=row["collection_code"], status=row["status"]),
    )
    console.print(detail("Collection", chosen))
