from interfaces.cli.records import choose
from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get collection")
    found = rows(database_path, "SELECT * FROM collections ORDER BY id")
    chosen = choose(
        "Collection",
        found,
        lambda row: "{code} {status}".format(code=row["collection_code"], status=row["status"]),
    )
    console.print(detail("Collection", chosen))
