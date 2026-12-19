"""Shift calendars: split an analysis window into named shift windows."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta


@dataclass(frozen=True)
class Shift:
    name: str
    start: time
    end: time  # may be earlier than start => crosses midnight

    @classmethod
    def parse(cls, spec: str) -> "Shift":
        """Parse 'A=06:00-14:00'."""
        try:
            name, span = spec.split("=", 1)
            s, e = span.split("-", 1)
            return cls(name.strip(), time.fromisoformat(s.strip()), time.fromisoformat(e.strip()))
        except ValueError as exc:
            raise ValueError(f"bad shift spec {spec!r}, expected NAME=HH:MM-HH:MM") from exc


DEFAULT_SHIFTS = (
    Shift("A", time(6), time(14)),
    Shift("B", time(14), time(22)),
    Shift("C", time(22), time(6)),
)


@dataclass(frozen=True)
class Window:
    label: str
    start: datetime
    end: datetime


def shift_windows(start: datetime, end: datetime, shifts=DEFAULT_SHIFTS) -> list[Window]:
    """All shift occurrences overlapping [start, end), clipped to it, in time order."""
    out: list[Window] = []
    day = (start - timedelta(days=1)).date()
    while datetime.combine(day, time()) < end:
        for sh in shifts:
            s = datetime.combine(day, sh.start)
            e = datetime.combine(day, sh.end)
            if e <= s:
                e += timedelta(days=1)
            cs, ce = max(s, start), min(e, end)
            if ce > cs:
                out.append(Window(f"{s.date().isoformat()} {sh.name}", cs, ce))
        day += timedelta(days=1)
    return sorted(out, key=lambda w: w.start)
