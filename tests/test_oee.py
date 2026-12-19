from datetime import datetime, timedelta

import pytest

from oee_analyzer import analyze, build_intervals, compute_oee, downtime_pareto
from oee_analyzer.models import CountEvent, State, StateEvent

from .conftest import T0

END = T0 + timedelta(hours=1)


def result(hour_log, **kw):
    states, counts = hour_log
    return compute_oee(build_intervals(states, END), counts, "M", T0, END, 1.0, **kw)


def test_worked_example(hour_log):
    r = result(hour_log)
    assert r.planned_s == 3300
    assert r.run_s == 2340
    assert (r.breakdown_s, r.setup_s, r.minor_stop_s, r.idle_s) == (600, 300, 60, 0)
    assert r.operating_s == 2400
    assert r.availability == pytest.approx(2400 / 3300)
    assert r.performance == pytest.approx(2100 / 2400)
    assert r.quality == pytest.approx(2000 / 2100)
    assert r.oee == pytest.approx(2000 / 3300)
    assert r.failures == 1 and r.minor_stop_count == 1
    assert r.mttr_s == 600 and r.mtbf_s == 2400
    assert r.warnings == []


def test_losses_add_up_to_planned_time(hour_log):
    r = result(hour_log)
    losses = r.losses()
    assert losses["reduced_speed"] == pytest.approx(240)
    assert sum(losses.values()) == pytest.approx(r.planned_s)
    assert losses["fully_productive"] / r.planned_s == pytest.approx(r.oee)


def test_micro_stop_threshold_moves_loss_from_performance_to_availability(hour_log):
    r = result(hour_log, micro_stop_s=30)
    assert r.minor_stop_count == 0 and r.failures == 2
    assert r.breakdown_s == 660
    assert r.availability == pytest.approx(2340 / 3300)
    # OEE itself does not depend on how losses are classified
    assert r.oee == pytest.approx(2000 / 3300)


def test_pareto_sorted_and_cumulative(hour_log):
    states, _ = hour_log
    rows = downtime_pareto(build_intervals(states, END), "M", T0, END)
    assert [(p.category, p.reason) for p in rows] == [
        ("breakdown", "Motor trip"), ("setup", "Changeover"), ("minor stop", "Jam")]
    assert rows[-1].cumulative_pct == 100.0
    assert all(a.seconds >= b.seconds for a, b in zip(rows, rows[1:]))


def test_performance_sanity_warning(hour_log):
    states, _ = hour_log
    counts = [CountEvent(T0 + timedelta(minutes=5), "M", 5000, 0)]
    r = compute_oee(build_intervals(states, END), counts, "M", T0, END, 1.0)
    assert r.performance > 1.05
    assert any("ideal cycle" in w for w in r.warnings)


def test_coverage_warning_when_log_starts_late(hour_log):
    states, counts = hour_log
    r = compute_oee(build_intervals(states, END), counts, "M", T0 - timedelta(hours=1), END, 1.0)
    assert any("covers only 50%" in w for w in r.warnings)
    assert r.planned_s == 3300  # time without data is not counted as planned


def test_counts_window_is_half_open(hour_log):
    states, _ = hour_log
    counts = [CountEvent(T0, "M", 7, 0), CountEvent(END, "M", 3, 0)]
    r = compute_oee(build_intervals(states, END), counts, "M", T0, END, 1.0)
    assert r.good == 3  # (start, end]


def test_analyze_splits_by_shift_and_requires_cycle_times():
    s = [StateEvent(datetime(2026, 1, 1, 13, 0), "X", State.RUN),
         StateEvent(datetime(2026, 1, 1, 15, 0), "X", State.DOWN, "Trip")]
    c = [CountEvent(datetime(2026, 1, 1, 13, 30), "X", 100, 0),
         CountEvent(datetime(2026, 1, 1, 14, 30), "X", 100, 0)]
    a = analyze(s, c, {"X": 10.0}, end=datetime(2026, 1, 1, 16, 0))
    assert [r.label for r in a.by_shift] == ["2026-01-01 A", "2026-01-01 B"]
    shift_a, shift_b = a.by_shift
    assert shift_a.good == 100 and shift_a.availability == 1.0
    assert shift_b.breakdown_s == 3600 and shift_b.availability == pytest.approx(0.5)
    with pytest.raises(ValueError, match="no ideal cycle"):
        analyze(s, c, {"Y": 1.0})


def test_invalid_inputs():
    with pytest.raises(ValueError):
        analyze([], [], 1.0)
    with pytest.raises(ValueError):
        compute_oee([], [], "M", T0, END, 0)
