"""Shared parsing and aggregation helpers for the log pipeline."""
import re
from collections import Counter

LOG_PATTERN = re.compile(
    r'^([^ ]+) [^ ]+ [^ ]+ \[[^]]+\] "([A-Z]+) ([^ ]+) [^"]+" (\d{3}) (\d+)$'
)


def parse_line(line):
    match = LOG_PATTERN.match(line.rstrip("\r\n"))
    if not match:
        return None
    ip, method, path, status, nbytes = match.groups()
    status = int(status)
    return {
        "ip": ip,
        "method": method,
        "path": path,
        "status": status,
        "bytes": int(nbytes),
        "bucket": f"{status // 100}xx",
    }


def aggregate(records):
    ips, ip_bytes, statuses, paths = Counter(), Counter(), Counter(), Counter()
    valid = 0
    for record in records:
        if record is None:
            continue
        ips[record["ip"]] += 1
        ip_bytes[record["ip"]] += record["bytes"]
        statuses[record["bucket"]] += 1
        paths[record["path"]] += 1
        valid += 1
    return {
        "ips": ips,
        "ip_bytes": ip_bytes,
        "statuses": statuses,
        "paths": paths,
        "valid": valid,
    }


def merge_stats(parts):
    merged = {
        "ips": Counter(),
        "ip_bytes": Counter(),
        "statuses": Counter(),
        "paths": Counter(),
        "valid": 0,
    }
    for part in parts:
        merged["ips"].update(part["ips"])
        merged["ip_bytes"].update(part["ip_bytes"])
        merged["statuses"].update(part["statuses"])
        merged["paths"].update(part["paths"])
        merged["valid"] += part["valid"]
    return merged


def public_stats(stats):
    top = stats["ips"].most_common(1)
    return {
        "status_counts": dict(stats["statuses"]),
        "valid_lines": stats["valid"],
        "top_ip": top[0][0] if top else None,
        "top_ip_requests": top[0][1] if top else 0,
    }
