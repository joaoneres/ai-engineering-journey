from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc)


def format_utc(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_utc(text):
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def duration_ms(started_at, finished_at):
    delta = parse_utc(finished_at) - parse_utc(started_at)
    return int(delta.total_seconds() * 1000)
