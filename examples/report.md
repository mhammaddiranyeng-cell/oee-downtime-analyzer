# OEE & Downtime Report

Window: **2026-12-18 06:00** → **2026-12-19 06:00**  ·  minor-stop threshold: 120 s

## Shift handover summary

- **BALER-02** — OEE 75.6% (world class ≈ 85%). Weakest factor: availability 82.9%. Biggest loss: idle / starved / blocked (10.0% of planned time); top stop reason **Starved by SORTER-01** (136 min, 11×). Action: balance the line: check upstream feed and downstream buffer capacity.
- **SORTER-01** — OEE 71.3% (world class ≈ 85%). Weakest factor: availability 83.4%. Biggest loss: breakdowns (10.2% of planned time); top stop reason **Camera / vision fault** (73 min, 6×). Action: run a 5-Why on the top breakdown reason and check spare-parts stock.
- Best shift: 2026-12-18 B on BALER-02 (77.4%); worst: 2026-12-18 C on SORTER-01 (68.4%).

## Overall

| Machine | Availability | Performance | Quality | OEE | Good | Rejects | Failures | Minor stops | MTTR (min) | MTBF (min) |
|---|---|---|---|---|---|---|---|---|---|---|
| BALER-02 | 82.9% | 92.1% | 99.0% | **75.6%** | 10,207 | 103 | 9 | 3 | 6.6 | 124.4 |
| SORTER-01 | 83.4% | 88.7% | 96.5% | **71.3%** | 57,786 | 2,123 | 12 | 23 | 11.5 | 93.8 |

## Loss waterfall (share of planned time)

### BALER-02

```
Fully productive           ███████████████████████·······  75.6%  (1,021 min)
Breakdowns                 █·····························   4.4%  (59 min)
Setup & adjustments        █·····························   2.7%  (36 min)
Idle / starved / blocked   ███···························  10.0%  (136 min)
Minor stops                ······························   0.2%  (3 min)
Reduced speed              ██····························   6.3%  (85 min)
Quality rejects            ······························   0.8%  (10 min)
```

### SORTER-01

```
Fully productive           █████████████████████·········  71.3%  (963 min)
Breakdowns                 ███···························  10.2%  (138 min)
Setup & adjustments        █·····························   2.7%  (36 min)
Idle / starved / blocked   █·····························   3.7%  (50 min)
Minor stops                █·····························   1.8%  (25 min)
Reduced speed              ██····························   7.6%  (103 min)
Quality rejects            █·····························   2.6%  (35 min)
```

## By shift

| Shift / machine | Availability | Performance | Quality | OEE | Good | Rejects | Failures | Minor stops | MTTR (min) | MTBF (min) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-18 A · BALER-02 | 82.4% | 93.6% | 99.0% | **76.3%** | 3,433 | 36 | 2 | 0 | 3.8 | 185.3 |
| 2026-12-18 A · SORTER-01 | 85.8% | 90.3% | 96.5% | **74.7%** | 20,164 | 742 | 3 | 5 | 12.7 | 128.7 |
| 2026-12-18 B · BALER-02 | 87.0% | 89.9% | 99.0% | **77.4%** | 3,483 | 36 | 3 | 1 | 9.9 | 130.5 |
| 2026-12-18 B · SORTER-01 | 84.2% | 87.3% | 96.5% | **70.9%** | 19,151 | 702 | 5 | 7 | 11.8 | 75.8 |
| 2026-12-18 C · BALER-02 | 79.4% | 93.0% | 99.1% | **73.1%** | 3,291 | 31 | 4 | 2 | 5.4 | 89.3 |
| 2026-12-18 C · SORTER-01 | 80.3% | 88.3% | 96.5% | **68.4%** | 18,471 | 679 | 4 | 11 | 10.1 | 90.3 |

## Downtime Pareto

### BALER-02

| Category | Reason | Stops | Minutes | Cum. % |
|---|---|---|---|---|
| idle | Starved by SORTER-01 | 11 | 135.7 | 58.0% |
| breakdown | Wire tie misfeed | 8 | 36.6 | 73.6% |
| setup | Shift changeover / cleaning | 3 | 36.0 | 89.0% |
| breakdown | Hydraulic overpressure | 1 | 22.4 | 98.6% |
| minor stop | Wire tie misfeed | 3 | 3.2 | 100.0% |

### SORTER-01

| Category | Reason | Stops | Minutes | Cum. % |
|---|---|---|---|---|
| breakdown | Camera / vision fault | 6 | 73.4 | 29.5% |
| breakdown | Reject air-jet pressure low | 6 | 64.2 | 55.4% |
| idle | Infeed hopper empty | 6 | 41.5 | 72.1% |
| setup | Shift changeover / cleaning | 3 | 36.0 | 86.5% |
| minor stop | Conveyor jam | 23 | 24.6 | 96.5% |
| idle | Outfeed bin full | 2 | 8.8 | 100.0% |

