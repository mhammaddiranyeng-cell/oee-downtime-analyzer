# oee-downtime-analyzer

[![CI](https://github.com/mhammaddiranyeng-cell/oee-downtime-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/mhammaddiranyeng-cell/oee-downtime-analyzer/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![Deps](https://img.shields.io/badge/runtime%20deps-stdlib%20only-brightgreen)

**OEE, Six Big Losses, MTBF/MTTR and a downtime Pareto from raw PLC machine-state logs — per machine and per shift — with an optional Claude-written shift-handover note.**

## The problem

Most small plants already *have* the data for OEE: every PLC knows when the line is running, faulted, starved or in changeover, and every line has a part counter. What they don't have is a reliable way to turn those logs into numbers that a shift supervisor trusts. Spreadsheets get the definitions wrong (are 40-second jams an availability loss or a performance loss? is a meal break planned time?), and commercial MES packages are out of reach for a recycling plant in the Bekaa.

`oee-downtime-analyzer` takes two plain CSV exports — **state changes** and **part counts** — and produces a report that:

- computes **Availability × Performance × Quality = OEE** with explicit, tested definitions;
- splits planned time into **fully productive time + the Six Big Losses** (the bars always add up to 100%);
- separates **minor stops** (short jams → performance loss) from **breakdowns** (→ availability loss) with a configurable threshold;
- reports **MTTR / MTBF**, a **downtime Pareto** by reason, and the same KPIs **per shift** (A/B/C or your own calendar, night shifts across midnight included);
- flags **data-quality problems**: performance > 100% (wrong ideal cycle time), gaps in the state log, counts while never in RUN;
- writes a **shift-handover summary** with Claude (`claude-opus-5-5`) when `ANTHROPIC_API_KEY` is set, and a deterministic rule-based one otherwise.

It ships with a **simulator of a two-machine waste-sorting line** (optical sorter → baler, modelled on the RiverExtract line) so everything runs with zero hardware and zero API keys.

## How it works

```
 PLC / SCADA historian                       oee_analyzer
 ─────────────────────                       ────────────────────────────────────────────────
 states.csv  ──►  build_intervals()  ──►  classify each interval ──►  compute_oee() per window
 timestamp,machine,state,reason             RUN | PLANNED_STOP |          ├─ overall
                                            SETUP | DOWN/IDLE            └─ per shift (shift_windows)
 counts.csv  ──►  (start, end] bucketing       ├─ < 120 s → minor stop
 timestamp,machine,good,reject                 └─ ≥ 120 s → breakdown / idle   downtime_pareto()
                                                                               summary: Claude │ rules
                                                                                       │
                                                                           Markdown / JSON report
```

| Term | Definition used |
|---|---|
| Planned time | observed time − `PLANNED_STOP` |
| Downtime | `SETUP` + `DOWN`/`IDLE` stops ≥ threshold |
| Operating time | planned time − downtime (minor stops stay inside) |
| Availability | operating time / planned time |
| Performance | ideal cycle × total count / operating time |
| Quality | good / total |
| OEE | A × P × Q = (ideal cycle × good) / planned time |

State names are normalised, so common PLC vocabularies work out of the box (`RUNNING`, `FAULT`, `STARVED`, `BLOCKED`, `CHANGEOVER`, `BREAK`, …).

## Example output

Excerpt from [`examples/report.md`](examples/report.md) (24 h of simulated data, offline summary):

```
## Overall
| Machine   | Availability | Performance | Quality | OEE   | Failures | Minor stops | MTTR | MTBF  |
| BALER-02  | 82.9%        | 92.1%       | 99.0%   | 75.6% | 9        | 3           | 6.6  | 124.4 |
| SORTER-01 | 83.4%        | 88.7%       | 96.5%   | 71.3% | 12       | 23          | 11.5 | 93.8  |

### SORTER-01 — loss waterfall (share of planned time)
Fully productive           █████████████████████·········  71.3%  (963 min)
Breakdowns                 ███···························  10.2%  (138 min)
Setup & adjustments        █·····························   2.7%  (36 min)
Idle / starved / blocked   █·····························   3.7%  (50 min)
Minor stops                █·····························   1.8%  (25 min)
Reduced speed              ██····························   7.6%  (103 min)

- SORTER-01 — OEE 71.3%. Weakest factor: availability 83.4%. Biggest loss: breakdowns
  (10.2% of planned time); top stop reason Camera / vision fault (73 min, 6×).
  Action: run a 5-Why on the top breakdown reason and check spare-parts stock.
```

## Quick start

```bash
git clone https://github.com/mhammaddiranyeng-cell/oee-downtime-analyzer
cd oee-downtime-analyzer
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. generate 24 h of a simulated sorting line
python -m oee_analyzer sample data --hours 24

# 2. analyse it (Markdown to stdout, or -o report.md, or --format json)
python -m oee_analyzer analyze data/states.csv data/counts.csv

# your own data: give ideal cycle times (s/part) and shifts
python -m oee_analyzer analyze states.csv counts.csv \
    --ideal-cycle FILLER=0.8 CAPPER=0.75 --micro-stop 90 \
    --shift Day=07:00-19:00 --shift Night=19:00-07:00 -o report.md

# optional: Claude-written handover note
export ANTHROPIC_API_KEY=...        # unset → rule-based summary, nothing breaks
```

### Input format

```csv
# states.csv — one row per state change
timestamp,machine,state,reason
2026-12-18T06:00:00,SORTER-01,SETUP,Shift changeover / cleaning
2026-12-18T06:12:00,SORTER-01,RUN,
2026-12-18T06:41:13,SORTER-01,DOWN,Conveyor jam

# counts.csv — parts produced since the previous row (deltas)
timestamp,machine,good,reject
2026-12-18T06:13:00,SORTER-01,52,2
```

### Library use

```python
from oee_analyzer import analyze
from oee_analyzer.logs import load_states, load_counts

a = analyze(load_states("states.csv"), load_counts("counts.csv"), {"SORTER-01": 1.0})
for r in a.overall:
    print(r.machine, f"{r.oee:.1%}", r.losses())
```

## Tests

```bash
pytest -q     # 27 tests
```

The core test is a hand-computed one-hour log (run → 1-min jam → 10-min motor trip → changeover → break → run) whose A, P, Q, OEE, MTTR, MTBF and loss buckets are checked against arithmetic done on paper; other tests cover threshold reclassification, half-open count windows, night shifts across midnight, CSV validation, simulator determinism, the Claude/offline fallback and the CLI end to end. CI runs the suite plus a CLI smoke test on every push.

## Project layout

```
oee_analyzer/
  models.py      State enum (+ PLC aliases), StateEvent, CountEvent, Interval
  logs.py        CSV load/save with line-numbered validation errors
  shifts.py      shift calendars, midnight-crossing windows
  oee.py         intervals, OEE, Six Big Losses, MTBF/MTTR, Pareto, analyze()
  simulator.py   deterministic 2-machine sorting-line simulator
  report.py      Markdown / JSON rendering, ASCII loss waterfall
  summary.py     Claude handover note with rule-based fallback
  cli.py         `sample` and `analyze` commands
```

## Tech

Python 3.12 (standard library only at runtime) · `anthropic` SDK (optional, `claude-opus-5-5`) · pytest · GitHub Actions.
Concepts: OEE (Nakajima / ISO 22400), Six Big Losses, TPM, MTBF/MTTR, Pareto analysis, PLC state modelling.

## Limitations / next steps

- A stop that spans a shift boundary is counted as a failure in both shifts (time is split correctly).
- Counts are attributed by timestamp; very coarse counter polling blurs shift boundaries.
- Next: OPC UA / Modbus collector that writes the two CSVs live, and an HTML dashboard.

## License

MIT
