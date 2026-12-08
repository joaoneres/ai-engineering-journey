from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc)


def format_utc(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
