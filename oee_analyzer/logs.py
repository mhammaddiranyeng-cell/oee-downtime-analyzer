"""CSV loading / saving for state and count logs.

states.csv:  timestamp,machine,state,reason
counts.csv:  timestamp,machine,good,reject      (per-interval deltas)
Timestamps are ISO-8601 (e.g. 2026-12-19T06:00:00).
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Iterable

from .models import CountEvent, State, StateEvent

STATE_FIELDS = ["timestamp", "machine", "state", "reason"]
COUNT_FIELDS = ["timestamp", "machine", "good", "reject"]


def _ts(raw: str) -> datetime:
    return datetime.fromisoformat(raw.strip())


def load_states(path: str | Path) -> list[StateEvent]:
    events: list[StateEvent] = []
    with open(path, newline="", encoding="utf-8") as fh:
        for lineno, row in enumerate(csv.DictReader(fh), start=2):
            try:
                events.append(StateEvent(_ts(row["timestamp"]), row["machine"].strip(),
                                         State.parse(row["state"]), (row.get("reason") or "").strip()))
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{path}:{lineno}: {exc}") from exc
    return sorted(events, key=lambda e: (e.machine, e.ts))


def load_counts(path: str | Path) -> list[CountEvent]:
    events: list[CountEvent] = []
    with open(path, newline="", encoding="utf-8") as fh:
        for lineno, row in enumerate(csv.DictReader(fh), start=2):
            try:
                good, reject = int(row["good"]), int(row["reject"])
                if good < 0 or reject < 0:
                    raise ValueError("counts must be non-negative deltas")
                events.append(CountEvent(_ts(row["timestamp"]), row["machine"].strip(), good, reject))
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{path}:{lineno}: {exc}") from exc
    return sorted(events, key=lambda e: (e.machine, e.ts))


def save_states(events: Iterable[StateEvent], path: str | Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(STATE_FIELDS)
        for e in events:
            w.writerow([e.ts.isoformat(), e.machine, e.state.value, e.reason])


def save_counts(events: Iterable[CountEvent], path: str | Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COUNT_FIELDS)
        for e in events:
            w.writerow([e.ts.isoformat(), e.machine, e.good, e.reject])
