from application.use_cases.run_job import run_sync
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import success
from interfaces.cli.tables import detail


def run(database_path):
    section("Sync")
    result = run_sync(database_path)
    console.print(detail("Sync", result))
    success("Execution {0}.".format(result["execution_version"]))
