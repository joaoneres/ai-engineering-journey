"""Redis connection and the named lane queue."""

import os

from redis import Redis
from rq import Queue

# One queue name shared by the worker, the scheduler, and the dashboard.
QUEUE_NAME = "lane"


def redis_url():
    """Redis URL from REDIS_URL, or the local default."""
    return os.environ.get("REDIS_URL", "redis://localhost:6379/0")


def connection(url=None):
    """Open a Redis connection for the given URL."""
    return Redis.from_url(url or redis_url())


def queue(url=None):
    """Return the lane queue on that connection."""
    return Queue(QUEUE_NAME, connection=connection(url))
