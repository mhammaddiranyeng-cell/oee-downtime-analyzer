"""Deterministic simulator of a small recycling / waste-sorting line.

Produces realistic PLC-style state-change logs and per-minute part counters
so the analyzer can be demonstrated without access to a real plant.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta

from .models import CountEvent, State, StateEvent


@dataclass(frozen=True)
class StopMode:
    state: State
    reason: str
    weight: float
    min_s: float
    max_s: float


@dataclass(frozen=True)
class MachineProfile:
    name: str
    ideal_cycle_s: float
    mean_run_s: float
    speed_factor: tuple[float, float]  # actual / ideal rate while running
    reject_rate: float
    stops: tuple[StopMode, ...]


DEFAULT_LINE = (
    MachineProfile(
        "SORTER-01", ideal_cycle_s=1.0, mean_run_s=1500, speed_factor=(0.85, 0.97), reject_rate=0.035,
        stops=(
            StopMode(State.DOWN, "Conveyor jam", 6, 20, 100),
            StopMode(State.DOWN, "Camera / vision fault", 1.5, 300, 1500),
            StopMode(State.DOWN, "Reject air-jet pressure low", 1, 240, 900),
            StopMode(State.IDLE, "Infeed hopper empty", 2.5, 180, 900),
            StopMode(State.IDLE, "Outfeed bin full", 1, 60, 400),
        )),
    MachineProfile(
        "BALER-02", ideal_cycle_s=6.0, mean_run_s=2400, speed_factor=(0.88, 0.99), reject_rate=0.01,
        stops=(
            StopMode(State.DOWN, "Hydraulic overpressure", 1, 600, 2400),
            StopMode(State.DOWN, "Wire tie misfeed", 3, 30, 400),
            StopMode(State.IDLE, "Starved by SORTER-01", 3, 120, 1200),
        )),
)


def simulate(start: datetime, hours: float = 24, seed: int = 7,
             line: tuple[MachineProfile, ...] = DEFAULT_LINE,
             changeover_min: float = 12, break_min: float = 30,
             ) -> tuple[list[StateEvent], list[CountEvent]]:
    """Simulate `hours` of operation from `start` (ideally a shift boundary)."""
    rng = random.Random(seed)
    end = start + timedelta(hours=hours)
    states: list[StateEvent] = []
    counts: list[CountEvent] = []

    # planned events at shift boundaries (06/14/22) and mid-shift breaks
    planned: list[tuple[datetime, State, str, float]] = []
    t = start.replace(minute=0, second=0, microsecond=0)
    while t < end:
        if t >= start and t.hour in (6, 14, 22):
            planned.append((t, State.SETUP, "Shift changeover / cleaning", changeover_min * 60))
        if t >= start and t.hour in (10, 18, 2):
            planned.append((t, State.PLANNED_STOP, "Meal break", break_min * 60))
        t += timedelta(hours=1)

    for m in line:
        now = start
        pending = sorted(planned)
        state_seq: list[tuple[datetime, State, str]] = []

        def emit(ts: datetime, st: State, why: str) -> None:
            if state_seq and state_seq[-1][1] == st and state_seq[-1][2] == why:
                return
            state_seq.append((ts, st, why))

        while now < end:
            if pending and pending[0][0] <= now:
                ts, st, why, dur = pending.pop(0)
                emit(now, st, why)
                now = min(end, now + timedelta(seconds=dur))
                continue
            run_s = max(1, round(rng.expovariate(1 / m.mean_run_s)))
            run_end = min(end, now + timedelta(seconds=run_s))
            if pending and pending[0][0] < run_end:
                run_end = pending[0][0]
            emit(now, State.RUN, "")
            # per-minute counters while running
            speed = rng.uniform(*m.speed_factor)
            tick = now
            while tick < run_end:
                nxt = min(run_end, tick + timedelta(seconds=60))
                produced = int(round((nxt - tick).total_seconds() / m.ideal_cycle_s * speed))
                rejects = sum(rng.random() < m.reject_rate for _ in range(produced))
                if produced:
                    counts.append(CountEvent(nxt, m.name, produced - rejects, rejects))
                tick = nxt
            now = run_end
            if now >= end or (pending and pending[0][0] <= now):
                continue
            mode = rng.choices(m.stops, weights=[s.weight for s in m.stops])[0]
            emit(now, mode.state, mode.reason)
            now = min(end, now + timedelta(seconds=round(rng.uniform(mode.min_s, mode.max_s))))

        states.extend(StateEvent(ts, m.name, st, why) for ts, st, why in state_seq)

    states.sort(key=lambda e: (e.machine, e.ts))
    counts.sort(key=lambda e: (e.machine, e.ts))
    return states, counts


def ideal_cycles(line: tuple[MachineProfile, ...] = DEFAULT_LINE) -> dict[str, float]:
    return {m.name: m.ideal_cycle_s for m in line}
