import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

import psycopg
from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from application.catalog import SyncPrompts
from application.get_request import GetRequest
from application.logs import log_event
from application.retry_webhooks import RetryWebhooks
from application.submit_request import SubmitRequest
from domain.errors import Conflict, Cooldown, InvalidInput, NotFound, ServiceUnavailable
from domain.values import RetryFilter
from infrastructure.container import Container, build_container, utc_now
from infrastructure.logging_json import configure_logging
from infrastructure.postgres.pool import migrate
from infrastructure.settings import Settings, get_settings
from interfaces.api.schemas import Accepted, Health, RequestOut, RetryOut, SubmitBody
from interfaces.api.security import protected
from interfaces.files import load_prompts

NOT_FOUND = "Não encontrado"


def create_app(settings: Settings | None = None, container: Container | None = None, *, prepare: bool = True) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        built = container or build_container(settings)
        if prepare:
            await migrate(settings.database_conninfo)
        await built.open()
        if prepare:
            await SyncPrompts(built.uow).execute(load_prompts())
        app.state.container = built
        log_event("api_started", environment=settings.environment)
        try:
            yield
        finally:
            await built.close()

    app = FastAPI(title="cloud-triage", version="1.0.0", lifespan=lifespan, docs_url="/docs", redoc_url=None)

    @app.middleware("http")
    async def correlation(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        started = time.perf_counter()
        response = await call_next(request)
        route = request.scope.get("route")
        log_event(
            "http_request",
            method=request.method,
            endpoint=getattr(route, "path", "unmatched"),
            status=response.status_code,
            duration_ms=int((time.perf_counter() - started) * 1000),
            http_request_id=request.state.request_id,
        )
        response.headers["X-Request-Id"] = request.state.request_id
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Without "input": the response never echoes the message back.
        errors = [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.exception_handler(InvalidInput)
    async def invalid_input(_: Request, exc: InvalidInput) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": exc.errors})

    @app.exception_handler(NotFound)
    async def not_found(_: Request, __: NotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": NOT_FOUND})

    @app.exception_handler(Conflict)
    async def conflict(_: Request, exc: Conflict) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(Cooldown)
    async def cooldown(_: Request, exc: Cooldown) -> JSONResponse:
        return JSONResponse(
            status_code=429,
            content={"detail": "Aguarde 1 minuto entre retries manuais da mesma mensagem"},
            headers={"Retry-After": str(exc.retry_after_seconds)},
        )

    async def unavailable(_: Request, exc: Exception) -> JSONResponse:
        log_event("service_unavailable", level=logging.ERROR, error=type(exc).__name__, what=str(exc)[:40])
        return JSONResponse(status_code=503, content={"detail": "Serviço indisponível"})

    app.add_exception_handler(ServiceUnavailable, unavailable)
    app.add_exception_handler(psycopg.OperationalError, unavailable)

    @app.get("/health", response_model=Health)
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    router = APIRouter(dependencies=protected)

    @router.post("/requests", status_code=202, response_model=Accepted)
    async def submit(body: SubmitBody, request: Request) -> dict[str, str]:
        c: Container = request.app.state.container
        created = await SubmitRequest(c.uow, c.queue, c.sanitizer, utc_now).execute(body.sender_type, body.message)
        return {"id": str(created.id), "status": created.status.value}

    @router.get("/requests/{request_id}", response_model=RequestOut)
    async def get(request_id: str, request: Request) -> dict:  # type: ignore[type-arg]
        c: Container = request.app.state.container
        return await GetRequest(c.uow).execute(_parse_id(request_id))

    @router.post("/requests/{request_id}/webhook-retries", status_code=202, response_model=RetryOut)
    async def retry(
        request_id: str, request: Request, only: RetryFilter = Query(default=RetryFilter.FAILED)
    ) -> dict:  # type: ignore[type-arg]
        c: Container = request.app.state.container
        report = await RetryWebhooks(c.uow, c.queue, utc_now).execute(_parse_id(request_id), only)
        return {"request_id": str(report.request_id), "retried": report.retried, "skipped": report.skipped}

    app.include_router(router)
    return app


def _parse_id(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise NotFound(value) from exc


def main() -> None:
    import uvicorn

    settings = get_settings()
    configure_logging(settings.environment, "api", settings.log_level)
    uvicorn.run(create_app(settings), host="0.0.0.0", port=8000, log_config=None, proxy_headers=True, forwarded_allow_ips="*")


if __name__ == "__main__":
    main()
