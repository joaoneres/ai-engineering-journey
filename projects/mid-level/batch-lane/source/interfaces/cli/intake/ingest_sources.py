from application.use_cases.ingest_source import ingest_sources
from domain.enums import SourceName
from interfaces.cli.style import section
from interfaces.cli.style import success


def run(database_path):
    section("Ingest all sources")
    names = [item.value for item in SourceName]
    count = ingest_sources(database_path, names)
    success("Ingested {0} new rows from {1} origins.".format(count, len(names)))
