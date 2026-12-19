from datetime import datetime, time

import pytest

from oee_analyzer.logs import load_counts, load_states, save_counts, save_states
from oee_analyzer.models import State
from oee_analyzer.shifts import Shift, shift_windows


@pytest.mark.parametrize("raw,expected", [
    ("run", State.RUN), ("Running", State.RUN), ("fault", State.DOWN),
    ("starved", State.IDLE), ("changeover", State.SETUP), ("planned stop", State.PLANNED_STOP)])
def test_state_aliases(raw, expected):
    assert State.parse(raw) is expected


def test_unknown_state():
    with pytest.raises(ValueError, match="unknown machine state"):
        State.parse("DANCING")


def test_csv_roundtrip(tmp_path, hour_log):
    states, counts = hour_log
    save_states(states, tmp_path / "s.csv")
    save_counts(counts, tmp_path / "c.csv")
    assert load_states(tmp_path / "s.csv") == states
    assert load_counts(tmp_path / "c.csv") == counts


def test_bad_row_reports_line(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("timestamp,machine,good,reject\n2026-01-01T00:00:00,M,5,1\n2026-01-01T00:01:00,M,-1,0\n")
    with pytest.raises(ValueError, match=r"c.csv:3"):
        load_counts(p)


def test_shift_windows_full_day():
    ws = shift_windows(datetime(2026, 1, 1, 6), datetime(2026, 1, 2, 6))
    assert [w.label for w in ws] == ["2026-01-01 A", "2026-01-01 B", "2026-01-01 C"]
    assert all((w.end - w.start).total_seconds() == 8 * 3600 for w in ws)


def test_night_shift_crosses_midnight_and_is_clipped():
    ws = shift_windows(datetime(2026, 1, 2, 0), datetime(2026, 1, 2, 7))
    assert ws[0].label == "2026-01-01 C" and ws[0].start == datetime(2026, 1, 2, 0)
    assert ws[1].label == "2026-01-02 A" and ws[1].end == datetime(2026, 1, 2, 7)


def test_shift_parse():
    assert Shift.parse("Day=07:00-19:00") == Shift("Day", time(7), time(19))
    with pytest.raises(ValueError):
        Shift.parse("nonsense")
