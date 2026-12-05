import os

from pymongo import MongoClient

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 27017
DEFAULT_DB = "audit_rail"


def mongo_url() -> str:
    return os.environ.get(
        "MONGO_URL",
        "mongodb://{host}:{port}".format(
            host=os.environ.get("MONGO_HOST", DEFAULT_HOST),
            port=os.environ.get("MONGO_PORT", DEFAULT_PORT),
        ),
    )


client = MongoClient(mongo_url())
database = client[os.environ.get("MONGO_DB", DEFAULT_DB)]
