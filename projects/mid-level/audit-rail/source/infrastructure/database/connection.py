import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = "5434"
DEFAULT_USER = "audit_rail"
DEFAULT_PASSWORD = "audit_rail"
DEFAULT_DB = "audit_rail"


def database_url() -> str:
    configured = os.environ.get("DATABASE_URL")
    if configured:
        return configured
    host = os.environ.get("POSTGRES_HOST", DEFAULT_HOST)
    port = os.environ.get("POSTGRES_PORT", DEFAULT_PORT)
    user = os.environ.get("POSTGRES_USER", DEFAULT_USER)
    password = os.environ.get("POSTGRES_PASSWORD", DEFAULT_PASSWORD)
    database = os.environ.get("POSTGRES_DB", DEFAULT_DB)
    return "postgresql+psycopg2://{user}:{password}@{host}:{port}/{database}".format(
        user=user,
        password=password,
        host=host,
        port=port,
        database=database,
    )


engine = create_engine(database_url())
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
