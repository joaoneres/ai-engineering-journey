from typing import List

from infrastructure.database.mongo import database


class MongoAuditEventRepository:
    def __init__(self, mongo_database=database):
        self._database = mongo_database

    def list(self) -> List[dict]:
        return list(self._database.audit_events.find({}, {"_id": 0}))
