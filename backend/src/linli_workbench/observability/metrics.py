from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from threading import RLock
from time import time
from typing import Any


def _labels_key(labels: dict[str, Any] | None) -> str:
    if not labels:
        return ""
    parts = [f"{key}={labels[key]}" for key in sorted(labels) if labels[key] is not None]
    return ",".join(parts)


def _metric_key(name: str, labels: dict[str, Any] | None = None) -> str:
    label_key = _labels_key(labels)
    return f"{name}|{label_key}" if label_key else name


@dataclass
class Timing:
    count: int = 0
    total_ms: float = 0.0
    max_ms: float = 0.0

    def observe(self, value_ms: float) -> None:
        self.count += 1
        self.total_ms += value_ms
        self.max_ms = max(self.max_ms, value_ms)

    def snapshot(self) -> dict[str, float | int]:
        avg = self.total_ms / self.count if self.count else 0.0
        return {
            "count": self.count,
            "totalMs": round(self.total_ms, 2),
            "avgMs": round(avg, 2),
            "maxMs": round(self.max_ms, 2),
        }


class MetricsRegistry:
    def __init__(self) -> None:
        self._lock = RLock()
        self._counters: dict[str, int] = defaultdict(int)
        self._gauges: dict[str, float] = {}
        self._timings: dict[str, Timing] = defaultdict(Timing)

    def inc(self, name: str, value: int = 1, **labels: Any) -> None:
        with self._lock:
            self._counters[_metric_key(name, labels)] += value

    def set_gauge(self, name: str, value: float, **labels: Any) -> None:
        with self._lock:
            self._gauges[_metric_key(name, labels)] = value

    def observe_ms(self, name: str, value_ms: float, **labels: Any) -> None:
        with self._lock:
            self._timings[_metric_key(name, labels)].observe(value_ms)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "generatedAt": round(time(), 3),
                "counters": dict(sorted(self._counters.items())),
                "gauges": dict(sorted(self._gauges.items())),
                "timings": {
                    key: value.snapshot()
                    for key, value in sorted(self._timings.items())
                },
            }

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._gauges.clear()
            self._timings.clear()


metrics = MetricsRegistry()


@dataclass
class Alert:
    kind: str
    severity: str
    message: str
    at: float
    context: dict[str, Any]

    def snapshot(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "severity": self.severity,
            "message": self.message,
            "at": round(self.at, 3),
            "context": self.context,
        }


class AlertRegistry:
    def __init__(self, maxlen: int = 200) -> None:
        self._lock = RLock()
        self._items: deque[Alert] = deque(maxlen=maxlen)

    def emit(
        self,
        kind: str,
        message: str,
        *,
        severity: str = "warning",
        **context: Any,
    ) -> None:
        alert = Alert(
            kind=kind,
            severity=severity,
            message=message,
            at=time(),
            context={key: value for key, value in context.items() if value is not None},
        )
        with self._lock:
            self._items.append(alert)
        metrics.inc("alerts.total", kind=kind, severity=severity)

    def snapshot(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._items)[-limit:]
        return [item.snapshot() for item in reversed(items)]

    def reset(self) -> None:
        with self._lock:
            self._items.clear()


alerts = AlertRegistry()


class WindowCounter:
    def __init__(self) -> None:
        self._lock = RLock()
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def add(self, key: str, *, window_seconds: float = 300.0) -> int:
        now = time()
        cutoff = now - window_seconds
        with self._lock:
            items = self._events[key]
            items.append(now)
            while items and items[0] < cutoff:
                items.popleft()
            return len(items)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


window_counter = WindowCounter()


def record_protocol_parse_failure(
    *,
    source: str,
    eventId: str | None = None,
    nodeId: str | None = None,
    stage: str | None = None,
    agentId: str | None = None,
    detail: str | None = None,
) -> None:
    metrics.inc("protocol.parse_failures.total", source=source, stage=stage, nodeId=nodeId)
    key = f"{source}:{stage or ''}:{nodeId or ''}"
    count = window_counter.add(key)
    if count >= 5:
        alerts.emit(
            "protocol_parse_failure_spike",
            "协议解析失败在 5 分钟窗口内达到阈值",
            severity="critical",
            source=source,
            eventId=eventId,
            nodeId=nodeId,
            stage=stage,
            agentId=agentId,
            count5m=count,
            detail=(detail or "")[:500],
        )
