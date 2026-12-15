"""Operations commands.

    python -m interfaces.cli.main migrate        apply the SQL migrations
    python -m interfaces.cli.main sync-prompts   store new prompt versions
    python -m interfaces.cli.main ingest         index new document versions
    python -m interfaces.cli.main usage [--days N]   tokens and cost of this environment
    python -m interfaces.cli.main evaluate       classify the sample messages and save a report
    python -m interfaces.cli.main history <request_id>   audit trail of one request
"""

import argparse
import asyncio
import json
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from application.catalog import IngestDocuments, SyncPrompts
from application.evaluate import Evaluate
from infrastructure.container import Container, build_container, utc_now
from infrastructure.logging_json import configure_logging
from infrastructure.postgres.pool import migrate
from infrastructure.settings import get_settings
from interfaces.files import PROJECT_ROOT, load_documents, load_prompts, load_samples


def _print(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, default=str))


async def _with_container(action) -> None:  # type: ignore[no-untyped-def]
    settings = get_settings()
    container = build_container(settings)
    await container.open()
    try:
        await action(container)
    finally:
        await container.close()


async def cmd_usage(container: Container, days: int | None) -> None:
    since = utc_now() - timedelta(days=days) if days else None
    async with container.uow() as uow:
        lines = await uow.inferences.usage(since)
    total = sum((line.estimated_cost for line in lines), Decimal(0))
    _print(
        {
            "environment": container.settings.environment,
            "since": since,
            "lines": [line.__dict__ for line in lines],
            "estimated_cost_usd": total,
        }
    )


async def cmd_evaluate(container: Container) -> None:
    report = await Evaluate(container.uow, container.llm, container.settings.environment).execute(
        load_samples(), utc_now()
    )
    data = report.as_dict()
    folder = PROJECT_ROOT / "evaluations"
    folder.mkdir(exist_ok=True)
    path = folder / f"{report.environment}-{utc_now():%Y%m%dT%H%M%SZ}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    _print({key: data[key] for key in ("environment", "model", "prompt", "total", "type_accuracy", "field_accuracy", "errors")})
    print(f"report saved to {path.relative_to(PROJECT_ROOT)}")


async def cmd_history(container: Container, request_id: UUID) -> None:
    async with container.uow() as uow:
        events = await uow.events.list_for_request(request_id)
        deliveries = await uow.deliveries.list_for_request(request_id)
    _print(
        {
            "events": [
                {"at": e.created_at, "event": e.event_type.value, "actor": e.actor.value, "details": e.details}
                for e in events
            ],
            "webhook_deliveries": [
                {
                    "id": d.id,
                    "status": d.status.value,
                    "attempts": d.attempt_count,
                    "manual_retries": d.manual_retry_count,
                    "last_http_status": d.last_http_status,
                    "last_error": d.last_error,
                }
                for d in deliveries
            ],
        }
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cloud-triage")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("migrate")
    sub.add_parser("sync-prompts")
    sub.add_parser("ingest")
    usage = sub.add_parser("usage")
    usage.add_argument("--days", type=int, default=None)
    sub.add_parser("evaluate")
    history = sub.add_parser("history")
    history.add_argument("request_id", type=UUID)
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.environment, "cli", "WARNING")

    if args.command == "migrate":
        applied = asyncio.run(migrate(settings.database_conninfo))
        _print({"applied": applied})
    elif args.command == "sync-prompts":
        async def sync(c: Container) -> None:
            _print((await SyncPrompts(c.uow).execute(load_prompts())).__dict__)
        asyncio.run(_with_container(sync))
    elif args.command == "ingest":
        async def ingest(c: Container) -> None:
            _print((await IngestDocuments(c.uow, c.embedder, utc_now).execute(load_documents())).__dict__)
        asyncio.run(_with_container(ingest))
    elif args.command == "usage":
        asyncio.run(_with_container(lambda c: cmd_usage(c, args.days)))
    elif args.command == "evaluate":
        asyncio.run(_with_container(cmd_evaluate))
    elif args.command == "history":
        asyncio.run(_with_container(lambda c: cmd_history(c, args.request_id)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
