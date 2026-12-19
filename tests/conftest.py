from datetime import datetime

import pytest

from oee_analyzer.models import CountEvent, State, StateEvent

T0 = datetime(2026, 12, 18, 6, 0)


def at(minute: int, second: int = 0) -> datetime:
    return T0.replace(minute=minute, second=second)


@pytest.fixture
def hour_log():
    """One hand-checked hour on machine M (ideal cycle 1 s/part).

    06:00 RUN · 06:20 1-min jam (minor stop) · 06:21 RUN · 06:30 10-min motor trip
    06:40 5-min changeover · 06:45 5-min break · 06:50 RUN until 07:00
    """
    states = [
        StateEvent(at(0), "M", State.RUN),
        StateEvent(at(20), "M", State.DOWN, "Jam"),
        StateEvent(at(21), "M", State.RUN),
        StateEvent(at(30), "M", State.DOWN, "Motor trip"),
        StateEvent(at(40), "M", State.SETUP, "Changeover"),
        StateEvent(at(45), "M", State.PLANNED_STOP, "Break"),
        StateEvent(at(50), "M", State.RUN),
    ]
    counts = [CountEvent(at(10), "M", 1000, 50), CountEvent(at(55), "M", 1000, 50)]
    return states, counts
