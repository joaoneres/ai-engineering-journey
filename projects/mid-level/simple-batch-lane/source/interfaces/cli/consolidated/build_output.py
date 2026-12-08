from application.use_cases.build_consolidated import build_consolidated
from infrastructure.databases.sqlite import default_consolidated_path
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import success
from interfaces.cli.tables import detail


def run(database_path):
    section("Build consolidated output")
    result = build_consolidated(database_path, str(default_consolidated_path()))
    shown = {
        "execution_version": result["execution_version"],
        "rows_read": result["rows_read"],
        "rows_written": result["rows_written"],
        "rows_rejected": result["rows_rejected"],
        "dates": ", ".join(result["dates"]) if result["dates"] else "—",
    }
    console.print(detail("Consolidated", shown))
    success("Execution {0}.".format(result["execution_version"]))
