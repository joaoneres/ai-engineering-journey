from application.use_cases.run_job import run_job
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import success
from interfaces.cli.tables import detail


def run(database_path):
    section("Run one pass")
    result = run_job(database_path)
    console.print(detail("Run", result))
    success("Execution {0}.".format(result["execution_version"]))
