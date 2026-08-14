"""
Metrics collection and structured logging.
"""
from __future__ import annotations
import logging
import time
from collections import defaultdict
from functools import wraps
from typing import Any

audit_logger = logging.getLogger("auditor")

class MetricsCollector:
    def __init__(self):
        self._counters: dict[str, int] = defaultdict(int)
        self._gauges: dict[str, float] = {}

    def increment_counter(self, name: str) -> None:
        self._counters[name] += 1

    def set_gauge(self, name: str, value: float) -> None:
        self._gauges[name] = value

    def get_counters(self) -> dict[str, int]:
        return dict(self._counters)

    def get_all_metrics(self) -> dict[str, Any]:
        return {"counters": dict(self._counters), "gauges": dict(self._gauges)}

    def format_prometheus(self) -> str:
        lines = []
        for k, v in self._counters.items():
            lines.append(f"# HELP {k} Counter")
            lines.append(f"# TYPE {k} counter")
            lines.append(f"{k} {v}")
        for k, v in self._gauges.items():
            lines.append(f"# HELP {k} Gauge")
            lines.append(f"# TYPE {k} gauge")
            lines.append(f"{k} {v}")
        return "\n".join(lines)

metrics_collector = MetricsCollector()

def timed(name: str):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.time()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed = time.time() - start
                metrics_collector.increment_counter(f"{name}_calls")
                metrics_collector.set_gauge(f"{name}_duration_ms", round(elapsed * 1000, 2))
        return wrapper
    return decorator
