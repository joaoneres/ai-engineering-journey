"""Default fixture paths for the simulated origins."""

from pathlib import Path


def project_root():
    return Path(__file__).resolve().parents[4]


def sources_directory():
    return project_root() / "data" / "sources"


def raw_directory():
    return sources_directory() / "raw"


def collections_api_path():
    return sources_directory() / "api" / "collections-api.json"


def clients_db_path():
    return sources_directory() / "sqlite" / "clients.sqlite"


def deliveries_file_path():
    return raw_directory() / "deliveries.parquet"


def drivers_json_path():
    return sources_directory() / "json" / "drivers.json"
