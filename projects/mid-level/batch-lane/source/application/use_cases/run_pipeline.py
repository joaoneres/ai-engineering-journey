from application.use_cases.alerts import STAGE_ATTEMPTS
from application.use_cases.alerts import alert_failure
from application.use_cases.alerts import alert_volume
from application.use_cases.build_consolidated import build_consolidated
from application.use_cases.run_job import run_job
from application.use_cases.stage_log import FAILED
from application.use_cases.stage_log import SUCCEEDED
from application.use_cases.stage_log import record_stage
from domain.services.clock import format_utc
from domain.services.clock import utc_now
from domain.enums import Stage


def run_pipeline(database_path, output_directory, clock=None, queue_pass=None, consolidate=None):
    clock = clock or utc_now
    queue_pass = queue_pass or run_job
    consolidate = consolidate or build_consolidated
    version = format_utc(clock())
    stages = []
    queue_result, failed = _run_stage(
        database_path,
        Stage.QUEUE_PASS,
        version,
        clock,
        lambda: queue_pass(
            database_path,
            clock=clock,
            execution_version=version,
            stage=Stage.QUEUE_PASS,
        ),
    )
    stages.extend(_pass_views(queue_result, version))
    if failed:
        stages.append(_audit_stage(database_path, version, clock, stages, failed=True, detail=queue_result["detail"]))
        return _result(version, True, stages)
    consolidated, failed = _run_stage(
        database_path,
        Stage.LOAD,
        version,
        clock,
        lambda: consolidate(
            database_path,
            output_directory,
            clock=clock,
            execution_version=version,
            stage=Stage.LOAD,
        ),
    )
    stages.append(consolidated)
    if failed:
        stages.append(_audit_stage(database_path, version, clock, stages, failed=True, detail=consolidated["detail"]))
        return _result(version, True, stages)
    stages.append(_audit_stage(database_path, version, clock, stages, failed=False))
    return _result(version, False, stages)


def _pass_views(queue_result, version):
    """Turn one queue pass into the three stages it already recorded."""
    if queue_result["status"] == FAILED.value:
        return [queue_result]
    accepted = queue_result["rows_written"]
    rejected = queue_result["rows_rejected"]
    return [
        _view(
            Stage.VALIDATION.value,
            queue_result["started_at"],
            queue_result["finished_at"],
            queue_result["rows_read"],
            accepted,
            rejected,
            queue_result["status"],
            None,
        ),
        _view(
            Stage.TRANSFORMATION.value,
            queue_result["started_at"],
            queue_result["finished_at"],
            accepted,
            accepted,
            0,
            queue_result["status"],
            None,
        ),
        _view(
            Stage.LOAD.value,
            queue_result["started_at"],
            queue_result["finished_at"],
            accepted,
            accepted,
            0,
            queue_result["status"],
            None,
        ),
    ]


def _audit_stage(database_path, version, clock, stages, failed, detail=None):
    """Close the execution with an audit row. It does not change business data."""
    started_at = format_utc(clock())
    finished_at = format_utc(clock())
    rows_read = sum(stage["rows_read"] for stage in stages)
    rows_written = sum(stage["rows_written"] for stage in stages)
    rows_rejected = sum(stage["rows_rejected"] for stage in stages)
    rows_delayed = sum(stage.get("rows_delayed", 0) for stage in stages)
    status = FAILED if failed else SUCCEEDED
    record_stage(
        database_path,
        Stage.AUDIT,
        status,
        version,
        started_at,
        finished_at,
        rows_read,
        rows_written,
        rows_rejected,
        detail,
        rows_inserted=rows_written,
        rows_delayed=rows_delayed,
    )
    return _view(
        Stage.AUDIT.value,
        started_at,
        finished_at,
        rows_read,
        rows_written,
        rows_rejected,
        status.value,
        detail,
    )


def _run_stage(database_path, stage, version, clock, action):
    last_error = None
    started_at = format_utc(clock())
    for attempt in range(1, STAGE_ATTEMPTS + 1):
        started_at = format_utc(clock())
        try:
            result = action()
        except Exception as error:
            last_error = error
            alert_failure(stage, attempt, str(error))
            if attempt < STAGE_ATTEMPTS:
                continue
            finished_at = format_utc(clock())
            record_stage(
                database_path,
                stage,
                FAILED,
                version,
                started_at,
                finished_at,
                0,
                0,
                0,
                str(error),
            )
            return _view(stage.value, started_at, finished_at, 0, 0, 0, FAILED.value, str(error)), True
        alert_volume(
            stage,
            result["rows_read"],
            result["rows_rejected"],
            result.get("rows_delayed", 0),
        )
        return _view(
            stage.value,
            result["started_at"],
            result["finished_at"],
            result["rows_read"],
            result["rows_written"],
            result["rows_rejected"],
            "succeeded",
            None,
        ), False
    raise RuntimeError(str(last_error))


def _view(stage, started_at, finished_at, rows_read, rows_written, rows_rejected, status, detail):
    return {
        "stage": stage,
        "status": status,
        "started_at": started_at,
        "finished_at": finished_at,
        "rows_read": rows_read,
        "rows_written": rows_written,
        "rows_rejected": rows_rejected,
        "detail": detail,
    }


def _result(version, stopped, stages):
    return {
        "execution_version": version,
        "stopped": stopped,
        "stages": stages,
    }
