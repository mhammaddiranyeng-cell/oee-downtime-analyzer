"""OEE, Six Big Losses, MTBF/MTTR and downtime Pareto from state + count logs.

Definitions (Nakajima / ISO 22400 style):

    planned time   = observed time - PLANNED_STOP time
    downtime       = DOWN + IDLE stops >= micro-stop threshold, plus all SETUP
    operating time = planned time - downtime     (includes short "minor" stops)
    Availability   = operating time / planned time
    Performance    = ideal cycle time x total count / operating time
    Quality        = good count / total count
    OEE            = A x P x Q  ==  fully productive time / planned time

Short DOWN/IDLE stops are *minor stops*: they hurt Performance, not
Availability, which is how most plants treat sub-2-minute jams.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable, Mapping, Sequence

from .models import CountEvent, Interval, State, StateEvent
from .shifts import DEFAULT_SHIFTS, Shift, shift_windows

DEFAULT_MICRO_STOP_S = 120.0
PERFORMANCE_SANITY_LIMIT = 1.05


def build_intervals(events: Sequence[StateEvent], end: datetime) -> list[Interval]:
    """Turn state-change events into closed intervals; the last runs until `end`."""
    by_machine: dict[str, list[StateEvent]] = defaultdict(list)
    for ev in events:
        by_machine[ev.machine].append(ev)
    out: list[Interval] = []
    for machine, evs in by_machine.items():
        evs.sort(key=lambda e: e.ts)
        for cur, nxt in zip(evs, list(evs[1:]) + [None]):
            stop = nxt.ts if nxt else end
            if stop > cur.ts:
                out.append(Interval(machine, cur.state, cur.reason, cur.ts, stop))
    return out


def is_minor_stop(iv: Interval, micro_stop_s: float) -> bool:
    return iv.state in (State.DOWN, State.IDLE) and iv.seconds < micro_stop_s


@dataclass
class OeeResult:
    machine: str
    label: str
    start: datetime
    end: datetime
    ideal_cycle_s: float
    observed_s: float = 0.0
    planned_stop_s: float = 0.0
    breakdown_s: float = 0.0
    idle_s: float = 0.0
    setup_s: float = 0.0
    minor_stop_s: float = 0.0
    minor_stop_count: int = 0
    run_s: float = 0.0
    good: int = 0
    reject: int = 0
    failures: int = 0
    warnings: list[str] = field(default_factory=list)

    # ---- derived -------------------------------------------------------
    @property
    def planned_s(self) -> float:
        return self.observed_s - self.planned_stop_s

    @property
    def downtime_s(self) -> float:
        return self.breakdown_s + self.idle_s + self.setup_s

    @property
    def operating_s(self) -> float:
        return self.planned_s - self.downtime_s

    @property
    def total(self) -> int:
        return self.good + self.reject

    @property
    def availability(self) -> float:
        return self.operating_s / self.planned_s if self.planned_s > 0 else 0.0

    @property
    def performance(self) -> float:
        return self.ideal_cycle_s * self.total / self.operating_s if self.operating_s > 0 else 0.0

    @property
    def quality(self) -> float:
        return self.good / self.total if self.total else 0.0

    @property
    def oee(self) -> float:
        return self.availability * self.performance * self.quality

    @property
    def mttr_s(self) -> float | None:
        return self.breakdown_s / self.failures if self.failures else None

    @property
    def mtbf_s(self) -> float | None:
        return self.operating_s / self.failures if self.failures else None

    def losses(self) -> dict[str, float]:
        """Planned time split into fully productive time + Six Big Losses (seconds)."""
        net_run = self.ideal_cycle_s * self.total
        return {
            "fully_productive": self.ideal_cycle_s * self.good,
            "breakdowns": self.breakdown_s,
            "setup_adjustments": self.setup_s,
            "idle_starved_blocked": self.idle_s,
            "minor_stops": self.minor_stop_s,
            "reduced_speed": max(0.0, self.run_s - net_run),
            "quality_rejects": self.ideal_cycle_s * self.reject,
        }

    def to_dict(self) -> dict:
        return {
            "machine": self.machine, "window": self.label,
            "start": self.start.isoformat(), "end": self.end.isoformat(),
            "planned_min": round(self.planned_s / 60, 1),
            "operating_min": round(self.operating_s / 60, 1),
            "availability": round(self.availability, 4),
            "performance": round(self.performance, 4),
            "quality": round(self.quality, 4),
            "oee": round(self.oee, 4),
            "good": self.good, "reject": self.reject,
            "failures": self.failures,
            "minor_stops": self.minor_stop_count,
            "mttr_min": None if self.mttr_s is None else round(self.mttr_s / 60, 1),
            "mtbf_min": None if self.mtbf_s is None else round(self.mtbf_s / 60, 1),
            "losses_min": {k: round(v / 60, 1) for k, v in self.losses().items()},
            "warnings": list(self.warnings),
        }


def compute_oee(intervals: Iterable[Interval], counts: Iterable[CountEvent], machine: str,
                start: datetime, end: datetime, ideal_cycle_s: float, label: str = "total",
                micro_stop_s: float = DEFAULT_MICRO_STOP_S) -> OeeResult:
    if ideal_cycle_s <= 0:
        raise ValueError("ideal cycle time must be positive")
    r = OeeResult(machine, label, start, end, ideal_cycle_s)
    for iv in intervals:
        if iv.machine != machine:
            continue
        c = iv.clip(start, end)
        if c is None:
            continue
        r.observed_s += c.seconds
        if c.state is State.PLANNED_STOP:
            r.planned_stop_s += c.seconds
        elif c.state is State.RUN:
            r.run_s += c.seconds
        elif c.state is State.SETUP:
            r.setup_s += c.seconds
        elif is_minor_stop(iv, micro_stop_s):  # classify on the *unclipped* length
            r.minor_stop_s += c.seconds
            r.minor_stop_count += 1
        elif c.state is State.DOWN:
            r.breakdown_s += c.seconds
            r.failures += 1
        else:
            r.idle_s += c.seconds
    for ce in counts:
        if ce.machine == machine and start < ce.ts <= end:
            r.good += ce.good
            r.reject += ce.reject

    window_s = (end - start).total_seconds()
    if r.observed_s < 0.99 * window_s:
        r.warnings.append(f"state log covers only {r.observed_s / window_s:.0%} of the window")
    if r.performance > PERFORMANCE_SANITY_LIMIT:
        r.warnings.append(f"performance {r.performance:.0%} > 100%: ideal cycle time "
                          f"{ideal_cycle_s}s is probably too slow")
    if r.total and r.run_s == 0:
        r.warnings.append("parts counted while machine never in RUN: check tag mapping")
    return r


@dataclass(frozen=True)
class ParetoRow:
    category: str
    reason: str
    count: int
    seconds: float
    cumulative_pct: float


def downtime_pareto(intervals: Iterable[Interval], machine: str | None, start: datetime,
                    end: datetime, micro_stop_s: float = DEFAULT_MICRO_STOP_S) -> list[ParetoRow]:
    agg: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0, 0.0])
    for iv in intervals:
        if machine and iv.machine != machine:
            continue
        if iv.state in (State.RUN, State.PLANNED_STOP):
            continue
        c = iv.clip(start, end)
        if c is None:
            continue
        if is_minor_stop(iv, micro_stop_s):
            cat = "minor stop"
        else:
            cat = {State.DOWN: "breakdown", State.IDLE: "idle", State.SETUP: "setup"}[iv.state]
        slot = agg[(cat, iv.reason or "(no reason)")]
        slot[0] += 1
        slot[1] += c.seconds
    rows = sorted(agg.items(), key=lambda kv: -kv[1][1])
    total = sum(v[1] for _, v in rows) or 1.0
    out, cum = [], 0.0
    for (cat, reason), (n, secs) in rows:
        cum += secs
        out.append(ParetoRow(cat, reason, int(n), secs, round(100 * cum / total, 1)))
    return out


@dataclass
class Analysis:
    start: datetime
    end: datetime
    micro_stop_s: float
    overall: list[OeeResult]
    by_shift: list[OeeResult]
    pareto: dict[str, list[ParetoRow]]

    def to_dict(self) -> dict:
        return {
            "start": self.start.isoformat(), "end": self.end.isoformat(),
            "micro_stop_s": self.micro_stop_s,
            "overall": [r.to_dict() for r in self.overall],
            "by_shift": [r.to_dict() for r in self.by_shift],
            "pareto": {m: [{"category": p.category, "reason": p.reason, "count": p.count,
                            "minutes": round(p.seconds / 60, 1), "cumulative_pct": p.cumulative_pct}
                           for p in rows] for m, rows in self.pareto.items()},
        }


def analyze(states: Sequence[StateEvent], counts: Sequence[CountEvent],
            ideal_cycle_s: Mapping[str, float] | float,
            start: datetime | None = None, end: datetime | None = None,
            shifts: Sequence[Shift] = DEFAULT_SHIFTS,
            micro_stop_s: float = DEFAULT_MICRO_STOP_S) -> Analysis:
    if not states:
        raise ValueError("state log is empty")
    start = start or min(e.ts for e in states)
    end = end or max([e.ts for e in states] + [c.ts for c in counts])
    if end <= start:
        raise ValueError("analysis window is empty")
    machines = sorted({e.machine for e in states})

    def cycle(m: str) -> float:
        if isinstance(ideal_cycle_s, (int, float)):
            return float(ideal_cycle_s)
        if m not in ideal_cycle_s:
            raise ValueError(f"no ideal cycle time given for machine {m!r}")
        return float(ideal_cycle_s[m])

    intervals = build_intervals(states, end)
    overall = [compute_oee(intervals, counts, m, start, end, cycle(m), "total", micro_stop_s)
               for m in machines]
    by_shift = [compute_oee(intervals, counts, m, w.start, w.end, cycle(m), w.label, micro_stop_s)
                for w in shift_windows(start, end, shifts) for m in machines]
    pareto = {m: downtime_pareto(intervals, m, start, end, micro_stop_s) for m in machines}
    return Analysis(start, end, micro_stop_s, overall, by_shift, pareto)
