"""Enqueue one intake pass. The caller does not run the pass itself."""

from infrastructure.queue.connection import queue
from infrastructure.queue.jobs import run_queue_pass


def enqueue_queue_pass(database_path, redis_url=None):
    """Put one intake pass on the lane queue for the worker."""
    # redis_url overrides REDIS_URL when the caller already knows the broker.
    return queue(redis_url).enqueue(run_queue_pass, database_path)
