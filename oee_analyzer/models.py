"""Core data types for machine-state and production-count logs."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class State(str, Enum):
    """Machine states as typically exposed by a PLC state word / PackML-lite."""

    RUN = "RUN"
    DOWN = "DOWN"  # unplanned stop: fault, jam, breakdown
    IDLE = "IDLE"  # starved / blocked: no material, downstream full
    SETUP = "SETUP"  # changeover, adjustment, cleaning
    PLANNED_STOP = "PLANNED_STOP"  # breaks, planned maintenance, no orders

    @classmethod
    def parse(cls, raw: str) -> "State":
        key = raw.strip().upper().replace(" ", "_").replace("-", "_")
        aliases = {"RUNNING": "RUN", "FAULT": "DOWN", "STOPPED": "DOWN",
                   "STARVED": "IDLE", "BLOCKED": "IDLE", "CHANGEOVER": "SETUP",
                   "PLANNED": "PLANNED_STOP", "BREAK": "PLANNED_STOP"}
        key = aliases.get(key, key)
        try:
            return cls(key)
        except ValueError as exc:
            raise ValueError(f"unknown machine state: {raw!r}") from exc


@dataclass(frozen=True)
class StateEvent:
    """A state change: the machine entered `state` at `ts` for `reason`."""

    ts: datetime
    machine: str
    state: State
    reason: str = ""


@dataclass(frozen=True)
class CountEvent:
    """Parts produced since the previous count event (delta, not cumulative)."""

    ts: datetime
    machine: str
    good: int
    reject: int

    @property
    def total(self) -> int:
        return self.good + self.reject


@dataclass(frozen=True)
class Interval:
    """A contiguous period a machine spent in one state."""

    machine: str
    state: State
    reason: str
    start: datetime
    end: datetime

    @property
    def seconds(self) -> float:
        return (self.end - self.start).total_seconds()

    def clip(self, start: datetime, end: datetime) -> "Interval | None":
        s, e = max(self.start, start), min(self.end, end)
        if e <= s:
            return None
        return Interval(self.machine, self.state, self.reason, s, e)
