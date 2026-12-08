from application.use_cases.ingest_source import ingest_source
from domain.enums import SourceName
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import success


def run(database_path):
    section("Ingest source")
    names = [item.value for item in SourceName]
    source_name = select("Origin", names)
    count = ingest_source(database_path, source_name)
    success("Ingested {0} new rows from {1}.".format(count, source_name))
