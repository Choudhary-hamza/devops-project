"""Print a comparison table of Locust runs.  Usage: python3 scripts/compare.py results/*_stats.csv"""
import csv
import os
import sys

cols = ["Request Count", "Failure Count", "Requests/s", "Average Response Time", "50%", "95%", "99%"]
print(f"{'run':28}" + "".join(f"{c:>14}" for c in ["requests", "failures", "req/s", "avg ms", "p50 ms", "p95 ms", "p99 ms"]))
for path in sys.argv[1:]:
    with open(path) as f:
        row = next(r for r in csv.DictReader(f) if r["Name"] == "Aggregated")
    name = os.path.basename(path).removesuffix("_stats.csv")
    print(f"{name:28}" + "".join(f"{float(row[c]):>14.1f}" for c in cols))
