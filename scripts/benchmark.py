"""Run with python -m scripts.benchmark. Times the detector only, not the HTTP service."""

from datetime import UTC, datetime, timedelta
from platform import python_version, system
from statistics import median
from timeit import repeat

from app.services.feature_extraction import peak_window


def legacy(times, window_seconds, min_count):
    # Same inner loop as b4bd00f, app/services/feature_extraction.py.
    ordered = sorted(times)
    for start in ordered:
        end_ts = start.timestamp() + window_seconds
        count = sum(1 for t in ordered if start.timestamp() <= t.timestamp() <= end_ts)
        if count >= min_count:
            return True
    return False


def current(times, window_seconds, min_count):
    start, end = peak_window(sorted(times), window_seconds)
    return end - start >= min_count


def main():
    print(f"{system()} Python {python_version()} | median of 3 runs | sparse timeline")
    origin = datetime(2026, 1, 1, tzinfo=UTC)
    for n in (250, 500, 1000):
        times = [origin + timedelta(hours=i) for i in reversed(range(n))]
        assert legacy(times, 3600, 6) == current(times, 3600, 6) is False
        old = median(repeat(lambda data=times: legacy(data, 3600, 6), repeat=3, number=1))
        new = median(repeat(lambda data=times: current(data, 3600, 6), repeat=3, number=100)) / 100
        print(f"{n:4d} transfers | legacy {old * 1000:8.3f} ms | sliding {new * 1000:6.3f} ms")


if __name__ == "__main__":
    main()
