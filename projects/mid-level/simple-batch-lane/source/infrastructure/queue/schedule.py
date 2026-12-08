"""Enqueue one intake pass every minute. The worker drains the queue."""

import os
import time

from infrastructure.databases.sqlite import default_database_path
from infrastructure.queue.intake_queue import enqueue_queue_pass


def main():
    """Loop until the process is stopped."""
    database_path = os.environ.get("LANE_DATABASE", str(default_database_path()))
    while True:
        enqueue_queue_pass(database_path)
        # The one-minute clock lives in this process, not inside run_job.
        time.sleep(60)


if __name__ == "__main__":
    main()
