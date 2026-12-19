import json
from datetime import datetime

import pytest

from oee_analyzer import analyze
from oee_analyzer import summary as summary_mod
from oee_analyzer.cli import main
from oee_analyzer.simulator import ideal_cycles, simulate

START = datetime(2026, 12, 18, 6, 0)


@pytest.fixture(scope="module")
def sim():
    return simulate(START, hours=24, seed=7)


@pytest.fixture(scope="module")
def analysis(sim):
    states, counts = sim
    return analyze(states, counts, ideal_cycles(), start=START, end=datetime(2026, 12, 19, 6, 0))


def test_simulator_is_deterministic(sim):
    assert simulate(START, hours=24, seed=7) == sim
    assert simulate(START, hours=24, seed=8) != sim


def test_simulated_line_is_plausible(analysis):
    assert {r.machine for r in analysis.overall} == {"SORTER-01", "BALER-02"}
    for r in analysis.overall:
        assert 0.3 < r.oee < 0.95, r.to_dict()
        assert r.performance <= 1.0 and r.quality > 0.9
        assert sum(r.losses().values()) == pytest.approx(r.planned_s, rel=1e-6)
        assert not r.warnings
    assert len(analysis.by_shift) == 6
    sorter = analysis.pareto["SORTER-01"]
    assert any(p.category == "minor stop" and p.reason == "Conveyor jam" for p in sorter)
    assert any(p.category == "setup" for p in sorter)


def test_offline_summary_without_key(analysis, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    text, source = summary_mod.summarize(analysis)
    assert source == "offline"
    assert "SORTER-01" in text and "BALER-02" in text and "Action:" in text


def test_claude_failure_falls_back(analysis, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    def boom(_):
        raise ConnectionError("no network")

    monkeypatch.setattr(summary_mod, "claude_summary", boom)
    text, source = summary_mod.summarize(analysis)
    assert source == "offline" and "ConnectionError" in text


def test_claude_path_used_when_key_present(analysis, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(summary_mod, "claude_summary", lambda a: "- all good")
    assert summary_mod.summarize(analysis) == ("- all good", "claude")
    assert summary_mod.summarize(analysis, use_llm=False)[1] == "offline"


def test_cli_end_to_end(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["sample", str(tmp_path), "--hours", "8"]) == 0
    s, c = str(tmp_path / "states.csv"), str(tmp_path / "counts.csv")
    out = tmp_path / "report.md"
    assert main(["analyze", s, c, "-o", str(out)]) == 0
    md = out.read_text()
    assert "# OEE & Downtime Report" in md and "Downtime Pareto" in md and "Fully productive" in md
    capsys.readouterr()
    assert main(["analyze", s, c, "--format", "json", "--no-llm"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert {r["machine"] for r in data["overall"]} == {"SORTER-01", "BALER-02"}
    assert main(["analyze", s, c, "--ideal-cycle", "OTHER=1"]) == 2
