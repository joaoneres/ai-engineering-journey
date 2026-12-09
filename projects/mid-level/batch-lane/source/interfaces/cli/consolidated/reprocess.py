from application.queries.browse import list_operation_dates
from application.use_cases.reprocess import reprocess
from domain.enums import SourceName
from infrastructure.databases.sqlite import default_consolidated_path
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import success
from interfaces.cli.style import warning
from interfaces.cli.tables import detail


def run(database_path):
    section("Reprocess")
    kind = select("What to reprocess?", ["Date", "Origin"])
    output = str(default_consolidated_path())
    if kind == "Date":
        dates = list_operation_dates(database_path)
        if not dates:
            warning("No consolidated date to reprocess.")
            return
        day = select("Date", dates)
        result = reprocess(database_path, output, day=day)
    else:
        source_name = select("Origin", [item.value for item in SourceName])
        result = reprocess(database_path, output, source_name=source_name)
    shown = {
        "kind": result["kind"],
        "execution_version": result["execution_version"],
        "ingested": result.get("ingested", 0),
        "rows_written": result["rows_written"],
        "dates": ", ".join(result["dates"]) if result["dates"] else "—",
    }
    console.print(detail("Reprocess", shown))
    success("Execution {0}.".format(result["execution_version"]))
