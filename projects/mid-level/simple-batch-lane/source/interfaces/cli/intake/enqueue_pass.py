"""Menu action that queues one intake pass and leaves the run to the worker."""

from infrastructure.queue.intake_queue import enqueue_queue_pass
from interfaces.cli.style import section
from interfaces.cli.style import success


def run(database_path):
    """Enqueue one pass and report the job id."""
    section("Enqueue one pass")
    # The menu returns after the job id is printed. The worker runs the pass.
    job = enqueue_queue_pass(database_path)
    success("Queued pass {0}.".format(job.id))
