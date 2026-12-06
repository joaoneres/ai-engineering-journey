from typing import List

from infrastructure.database.mongo import database


class MongoAuditEventRepository:
    def __init__(self, mongo_database=database):
        self._database = mongo_database

    def list(self) -> List[dict]:
        return list(self._database.audit_events.find({}, {"_id": 0}))

    def save(self, event: dict) -> dict:
        document = {
            "type": event["type"],
            "user": event["user"],
            "entity": event["entity"],
            "old": event.get("old"),
            "new": event.get("new"),
        }
        self._database.audit_events.insert_one(document)
        document.pop("_id", None)
        return document
