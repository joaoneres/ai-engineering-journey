from datetime import datetime, timezone
from uuid import UUID

import typer
from fastapi import Depends

from app.audit.observer import AuditObserver
from app.delivery.queries import list_deliveries, run_join, summary
from app.deps import call, get_cache, get_deliveries, get_observer, session_factory
from app.refund.errors import DomainError
from app.refund.service import approve_refund
from app.seeds.seed import load_seed
from app.shared.uow import UnitOfWork

app = typer.Typer(add_completion=False, help="Delivery and refund audit panel.")


def _print_rows(rows: list[dict]) -> None:
    if not rows:
        typer.echo("(empty)")
        return
    headers = list(rows[0].keys())
    typer.echo("\t".join(headers))
    for row in rows:
        typer.echo("\t".join("" if row[key] is None else str(row[key]) for key in headers))


def _when(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


def _refund_flag(value: str | None) -> bool | None:
    if value is None:
        return None
    if value not in {"yes", "no"}:
        raise DomainError("refund must be yes or no")
    return value == "yes"


@app.command()
def seed() -> None:
    """Replace tables with a fixed dataset."""
    session = session_factory()()
    try:
        pending = load_seed(session)
        session.commit()
    finally:
        session.close()
    typer.echo("seed loaded")
    for refund_id in pending:
        typer.echo(f"pending {refund_id}")


@app.command("list")
def list_command(
    page: int = 1,
    size: int = 10,
    status: str | None = None,
    customer: UUID | None = None,
    driver: UUID | None = None,
    start: str | None = None,
    end: str | None = None,
    refund: str | None = typer.Option(None, help="yes or no"),
) -> None:
    """Paginated deliveries. Filters stay applied. Result may come from Redis."""
    try:
        payload, cached = call(
            _list,
            page=page,
            size=size,
            status=status,
            customer_id=customer,
            driver_id=driver,
            start=_when(start),
            end=_when(end),
            has_refund=_refund_flag(refund),
        )
    except DomainError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
    typer.echo(f"page {payload['page']} size {payload['size']} total {payload['total']} cached {cached}")
    _print_rows(payload["rows"])


def _list(page, size, status, customer_id, driver_id, start, end, has_refund, deliveries=Depends(get_deliveries), cache=Depends(get_cache)):
    return list_deliveries(
        deliveries,
        cache,
        page=page,
        size=size,
        status=status,
        customer_id=customer_id,
        driver_id=driver_id,
        start=start,
        end=end,
        has_refund=has_refund,
    )


@app.command()
def joins(kind: str) -> None:
    """inner, left, or right."""
    try:
        rows = call(_joins, kind=kind)
    except DomainError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
    _print_rows(rows)


def _joins(kind: str, deliveries=Depends(get_deliveries)):
    return run_join(deliveries, kind)


@app.command()
def approve(
    refund_id: UUID,
    actor: str = "finance",
    fail: bool = False,
) -> None:
    """Approve one pending refund inside a transaction."""
    try:
        status = call(_approve, refund_id=refund_id, actor=actor, fail=fail)
    except DomainError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
    except RuntimeError as exc:
        typer.secho(f"rolled back: {exc}", fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=1)
    typer.echo(f"approved {refund_id} -> {status}")


def _approve(refund_id, actor, fail, observer=Depends(get_observer), cache=Depends(get_cache)):
    return approve_refund(refund_id, actor, fail, UnitOfWork(session_factory(), observer), cache)


@app.command("summary")
def summary_command() -> None:
    """Status counts. Cached in Redis, never the refund write itself."""
    payload, cached = call(_summary)
    typer.echo(f"cached {cached}")
    for status, count in sorted(payload.items()):
        typer.echo(f"{status} {count}")


def _summary(deliveries=Depends(get_deliveries), cache=Depends(get_cache)):
    return summary(deliveries, cache)


@app.command()
def audit(entity_id: str) -> None:
    """Audit events stored in Cassandra for one refund id."""
    for row in AuditObserver().events_for(entity_id):
        typer.echo(f"{row.occurred_at} {row.kind} {row.actor} {row.before} -> {row.after}")


def main() -> None:
    app()
