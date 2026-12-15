"""Measures how well screenshots are read.

    docker-compose run --rm backend python -m eval.run          what the app uses now
    docker-compose run --rm backend python -m eval.run --ocr    the fallback only
    ... --pause 7                                               stay under a free-tier rate limit
"""
import argparse
import os
import statistics
import time

parser = argparse.ArgumentParser()
parser.add_argument("--ocr", action="store_true")
parser.add_argument("--pause", type=float, default=0)
args = parser.parse_args()
if args.ocr:
    os.environ["GEMINI_API_KEY"] = ""  # before the app reads its settings

from app.ai import features  # noqa: E402

from .cases import CASES, TODAY, render  # noqa: E402

right = {"date": 0, "time": 0, "category": 0, "all three": 0}
seconds, providers, invented = [], {}, 0

for case in CASES:
    image = render(case)
    started = time.monotonic()
    found, provider, _ = features.extract(image, "image/png", TODAY, "Asia/Baku")
    seconds.append(time.monotonic() - started)
    providers[provider] = providers.get(provider, 0) + 1
    item = found[0] if found else None
    day = item.date.isoformat() if item and item.date else None
    start = item.start_time.strftime("%H:%M") if item and item.start_time else None
    checks = {"date": bool(item) and day == case.date, "time": bool(item) and start == case.time,
              "category": bool(item) and item.category == case.category}
    checks["all three"] = all(checks.values())
    for key, ok in checks.items():
        right[key] += ok
    invented += case.date is None and day is not None
    wrong = [f"{k}: {v} instead of {e}" for k, v, e in (
        ("date", day, case.date), ("time", start, case.time),
        ("category", item.category if item else None, case.category)) if v != e]
    print(f"{'ok   ' if checks['all three'] else 'WRONG'} {case.name:22} {'; '.join(wrong)}")
    time.sleep(args.pause)

total = len(CASES)
undated = sum(case.date is None for case in CASES)
print(f"\nRead by: {providers}")
for key, count in right.items():
    print(f"{key:10} {count}/{total}  {100 * count / total:.0f}%")
print(f"invented a date on {invented} of {undated} screenshots without one")
print(f"time per screenshot: median {statistics.median(seconds):.1f} s, slowest {max(seconds):.1f} s")
