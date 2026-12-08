"""Stage alerts on stderr. A failed or oversized stage is not silent."""

import json
import sys

STAGE_ATTEMPTS = 3
VOLUME_RATIO = 0.5


def emit_alert(kind, stage, detail, **fields):
    """Write one JSON alert line."""
    payload = {"alert": kind, "detail": detail, "stage": _name(stage)}
    payload.update(fields)
    sys.stderr.write(json.dumps(payload, sort_keys=True) + "\n")


def alert_failure(stage, attempt, detail):
    emit_alert("failed", stage, detail, attempt=attempt)


def alert_volume(stage, rows_read, rows_rejected, rows_delayed):
    """Warn when rejected or delayed rows pass half of what was read."""
    if rows_read <= 0:
        return False
    reasons = []
    if rows_rejected / float(rows_read) > VOLUME_RATIO:
        reasons.append("rejected")
    if rows_delayed / float(rows_read) > VOLUME_RATIO:
        reasons.append("delayed")
    if not reasons:
        return False
    emit_alert(
        "volume",
        stage,
        "unexpected {0} volume".format(" and ".join(reasons)),
        rows_delayed=rows_delayed,
        rows_read=rows_read,
        rows_rejected=rows_rejected,
    )
    return True


def _name(stage):
    return stage.value if hasattr(stage, "value") else stage
