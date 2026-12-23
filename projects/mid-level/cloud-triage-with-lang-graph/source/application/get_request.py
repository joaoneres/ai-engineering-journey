from typing import Any
from uuid import UUID

from application.views import request_view
from domain.errors import NotFound
from domain.ports import UnitOfWorkFactory


class GetRequest:
    def __init__(self, uow: UnitOfWorkFactory) -> None:
        self._uow = uow

    async def execute(self, request_id: UUID) -> dict[str, Any]:
        async with self._uow() as uow:
            request = await uow.requests.get(request_id)
        if request is None:
            raise NotFound(str(request_id))
        return request_view(request)
