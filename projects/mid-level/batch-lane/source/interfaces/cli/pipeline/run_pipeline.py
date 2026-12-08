from application.use_cases.run_pipeline import run_pipeline
from infrastructure.databases.sqlite import default_consolidated_path
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import success
from interfaces.cli.style import warning
from interfaces.cli.tables import grid


def run(database_path):
    section("Run pipeline")
    result = run_pipeline(database_path, str(default_consolidated_path()))
    console.print(grid("Pipeline", result["stages"], (
        "stage",
        "status",
        "rows_read",
        "rows_written",
        "rows_rejected",
    )))
    rejected = sum(stage["rows_rejected"] for stage in result["stages"])
    if rejected:
        warning("Permanent rejects were kept and not retried: {0}.".format(rejected))
    if result["stopped"]:
        failed = next(stage for stage in result["stages"] if stage["status"] == "failed")
        warning(failed["detail"])
        return
    success("Execution {0}.".format(result["execution_version"]))
