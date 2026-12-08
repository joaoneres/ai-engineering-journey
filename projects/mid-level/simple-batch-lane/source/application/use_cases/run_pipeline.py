from application.use_cases.build_consolidated import build_consolidated
from application.use_cases.run_job import run_job
from application.use_cases.stage_log import FAILED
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
    stages.append(queue_result)
    if failed:
        return _result(version, True, stages)
    consolidated, failed = _run_stage(
        database_path,
        Stage.CONSOLIDATED,
        version,
        clock,
        lambda: consolidate(
            database_path,
            output_directory,
            clock=clock,
            execution_version=version,
            stage=Stage.CONSOLIDATED,
        ),
    )
    stages.append(consolidated)
    return _result(version, failed, stages)


def _run_stage(database_path, stage, version, clock, action):
    started_at = format_utc(clock())
    try:
        result = action()
    except Exception as error:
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
