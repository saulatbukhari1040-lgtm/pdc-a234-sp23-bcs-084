"""CPU-only access-log summary program for local or remote execution."""
import argparse
import json
import re
import time
from collections import Counter

PATTERN = re.compile(r'^([^ ]+) [^ ]+ [^ ]+ \[[^]]+\] "([A-Z]+) ([^ ]+) [^"]+" (\d{3}) (\d+)$')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log_file")
    args = parser.parse_args()
    start = time.perf_counter()
    statuses, paths = Counter(), Counter()
    valid = 0
    with open(args.log_file, encoding="ascii") as source:
        for line in source:
            match = PATTERN.match(line.rstrip("\r\n"))
            if not match:
                continue
            _, _, path, status, _ = match.groups()
            statuses[f"{int(status) // 100}xx"] += 1
            paths[path] += 1
            valid += 1
    elapsed = time.perf_counter() - start
    print(json.dumps({
        "elapsed_seconds": elapsed, "valid_lines": valid,
        "status_counts": dict(statuses), "top_paths": paths.most_common(20)
    }, indent=2))


if __name__ == "__main__":
    main()
