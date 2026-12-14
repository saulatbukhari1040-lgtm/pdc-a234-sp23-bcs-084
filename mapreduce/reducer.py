#!/usr/bin/env python3
"""Hadoop Streaming reducer: sum path counts and emit the top 20."""
import sys
from collections import Counter

counts = Counter()
for line in sys.stdin:
    line = line.rstrip("\r\n")
    if not line:
        continue
    path, value = line.split("\t", 1)
    counts[path] += int(value)
for path, count in counts.most_common(20):
    print(f"{path}\t{count}")
