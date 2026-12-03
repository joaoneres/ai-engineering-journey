import uuid

from sqlalchemy import text

from app.delivery.model import Delivery
from app.refund.errors import RefundInvalid


class DeliveryRepository:
    def __init__(self, session) -> None:
        self.session = session

    def add(self, delivery: Delivery) -> None:
        self.session.add(delivery)

    def get(self, delivery_id: uuid.UUID) -> Delivery:
        row = self.session.get(Delivery, delivery_id)
        if row is None:
            raise RefundInvalid("delivery not found")
        return row

    def fetch(self, statement):
        return self.session.execute(statement).all()

    def count(self, statement):
        return self.session.scalar(statement)

    def fetch_sql(self, sql: str) -> list[dict]:
        result = self.session.execute(text(sql))
        return [dict(row._mapping) for row in result]
