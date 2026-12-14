#!/usr/bin/env python3
"""Hadoop Streaming mapper: emit a count for each requested path."""
import re
import sys

PATTERN = re.compile(r'"[A-Z]+ (\S+) [^"]+"')
for line in sys.stdin:
    match = PATTERN.search(line)
    if match:
        print(f"{match.group(1)}\t1")
