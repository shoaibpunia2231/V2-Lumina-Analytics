"""
Phase 12: Lightweight In-Process Application Metrics Registry

Tracks request throughput, failure rates, duration budgets, background jobs,
AI requests, uploads, notifications, auth failures, and quota violations.
Avoids high-cardinality labels (such as raw user IDs) and never exposes PII.
"""
import threading
from collections import defaultdict
from typing import Any, Dict


class MetricsRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: Dict[str, int] = defaultdict(int)
        self._duration_ms_sum: Dict[str, float] = defaultdict(float)
        self._duration_count: Dict[str, int] = defaultdict(int)

    def inc(self, metric_name: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[metric_name] += amount

    def observe_duration(self, route_group: str, duration_ms: float) -> None:
        with self._lock:
            self._duration_ms_sum[route_group] += duration_ms
            self._duration_count[route_group] += 1

    def record_http_request(self, method: str, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self._counters["requests_total"] += 1
            if status_code >= 500:
                self._counters["requests_failed_5xx"] += 1
            elif status_code >= 400:
                self._counters["requests_client_error_4xx"] += 1
            if status_code == 401 or status_code == 403:
                self._counters["auth_failures_total"] += 1
            if status_code == 402 or status_code == 429:
                self._counters["quota_or_ratelimit_total"] += 1
            self._duration_ms_sum[method.upper()] += duration_ms
            self._duration_count[method.upper()] += 1

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            avg_durations = {
                k: round(self._duration_ms_sum[k] / self._duration_count[k], 2)
                for k in self._duration_count
                if self._duration_count[k] > 0
            }
            return {
                "counters": dict(self._counters),
                "avg_duration_ms_by_method": avg_durations,
                "total_requests": self._counters.get("requests_total", 0),
                "total_5xx": self._counters.get("requests_failed_5xx", 0),
            }

    def to_prometheus_text(self) -> str:
        snap = self.snapshot()
        lines = [
            "# HELP lumina_metric Application runtime counter",
            "# TYPE lumina_metric counter",
        ]
        for key, val in sorted(snap["counters"].items()):
            safe_key = "".join(c if c.isalnum() or c == "_" else "_" for c in key)
            lines.append(f"lumina_{safe_key} {val}")
        for method, avg in sorted(snap["avg_duration_ms_by_method"].items()):
            lines.append(f'lumina_http_avg_duration_ms{{method="{method}"}} {avg}')
        return "\n".join(lines) + "\n"

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._duration_ms_sum.clear()
            self._duration_count.clear()


metrics_registry = MetricsRegistry()

