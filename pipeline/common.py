"""Shared Parse, Filter/Transform, and Aggregate helpers."""
import re
from collections import Counter

LOG_PATTERN = re.compile(
    r'^([^ ]+) [^ ]+ [^ ]+ \[[^]]+\] "([A-Z]+) ([^ ]+) [^"]+" (\d{3}) (\d+)$'
)


def parse_line(line):
    """Parse one raw access-log line without filtering or bucketing it."""
    match = LOG_PATTERN.match(line.rstrip("\r\n"))
    if not match:
        return None
    ip, method, path, status, nbytes = match.groups()
    return {
        "ip": ip,
        "method": method,
        "path": path,
        "status": int(status),
        "bytes": int(nbytes),
    }


def filter_transform(record):
    """Drop malformed/out-of-scope records and assign a status bucket."""
    if record is None:
        return None
    bucket = record["status"] // 100
    if bucket not in (2, 3, 4, 5):
        return None
    transformed = dict(record)
    transformed["bucket"] = f"{bucket}xx"
    return transformed


def empty_stats():
    return {
        "ips": Counter(),
        "ip_bytes": Counter(),
        "statuses": Counter(),
        "paths": Counter(),
        "valid": 0,
    }


def aggregate_valid(records):
    """Aggregate records which have already passed Filter/Transform."""
    stats = empty_stats()
    for record in records:
        stats["ips"][record["ip"]] += 1
        stats["ip_bytes"][record["ip"]] += record["bytes"]
        stats["statuses"][record["bucket"]] += 1
        stats["paths"][record["path"]] += 1
        stats["valid"] += 1
    return stats


def aggregate(records):
    """Sequential Parse -> Filter/Transform -> Aggregate for worker chunks."""
    return aggregate_valid(
        record for record in (filter_transform(item) for item in records)
        if record is not None
    )


def merge_stats(parts):
    merged = empty_stats()
    for part in parts:
        merged["ips"].update(part["ips"])
        merged["ip_bytes"].update(part["ip_bytes"])
        merged["statuses"].update(part["statuses"])
        merged["paths"].update(part["paths"])
        merged["valid"] += part["valid"]
    return merged


def public_stats(stats):
    """Fields shared by each assignment summary JSON file."""
    top = stats["ips"].most_common(1)
    return {
        "status_counts": dict(stats["statuses"]),
        "top_ip": top[0][0] if top else None,
        "top_ip_requests": top[0][1] if top else 0,
    }
