from application.use_cases.attach_file import attach_file
from domain.services.catalog import DESTINATIONS
from domain.enums import SourceFormat
from interfaces.cli.fields import required_text
from interfaces.cli.style import section
from interfaces.cli.style import select
from interfaces.cli.style import success


def run(database_path):
    section("Attach file")
    target = select("Destination table", list(DESTINATIONS))
    file_path = required_text("File path ({0})".format(SourceFormat.accepted_label()))
    count = attach_file(database_path, file_path, target)
    success("Attached {0} rows into {1}.".format(count, target))
