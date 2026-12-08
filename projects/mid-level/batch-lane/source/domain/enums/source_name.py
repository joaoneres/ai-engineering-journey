from enum import Enum


class SourceName(str, Enum):
    COLLECTIONS_API = "collections_api"
    CLIENTS_DB = "clients_db"
    DELIVERIES_FILE = "deliveries_file"
    DRIVERS_JSON = "drivers_json"

    @classmethod
    def accepted_label(cls):
        names = [item.value for item in cls]
        return "{0}, or {1}".format(", ".join(names[:-1]), names[-1])
