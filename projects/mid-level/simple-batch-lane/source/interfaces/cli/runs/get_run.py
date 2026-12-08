from interfaces.cli.records import choose
from interfaces.cli.store import rows
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import detail


def run(database_path):
    section("Get run")
    found = rows(database_path, "SELECT * FROM run_log ORDER BY id")
    chosen = choose(
        "Run",
        found,
        lambda row: "{id} read={read} written={written} rejected={rejected}".format(
            id=row["id"],
            read=row["rows_read"],
            written=row["rows_written"],
            rejected=row["rows_rejected"],
        ),
    )
    console.print(detail("Run", chosen))
