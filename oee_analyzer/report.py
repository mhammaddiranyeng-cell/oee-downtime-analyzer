"""Markdown / JSON rendering of an Analysis."""
from __future__ import annotations

import json

from .oee import Analysis, OeeResult

LOSS_LABELS = {
    "fully_productive": "Fully productive",
    "breakdowns": "Breakdowns",
    "setup_adjustments": "Setup & adjustments",
    "idle_starved_blocked": "Idle / starved / blocked",
    "minor_stops": "Minor stops",
    "reduced_speed": "Reduced speed",
    "quality_rejects": "Quality rejects",
}


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def bar(fraction: float, width: int = 30) -> str:
    n = max(0, min(width, round(fraction * width)))
    return "█" * n + "·" * (width - n)


def _minutes(s: float | None) -> str:
    return "–" if s is None else f"{s / 60:.1f}"


def _oee_row(r: OeeResult, first_col: str) -> str:
    return (f"| {first_col} | {pct(r.availability)} | {pct(r.performance)} | {pct(r.quality)} "
            f"| **{pct(r.oee)}** | {r.good:,} | {r.reject:,} | {r.failures} | {r.minor_stop_count} "
            f"| {_minutes(r.mttr_s)} | {_minutes(r.mtbf_s)} |")


HEADER = ("| {0} | Availability | Performance | Quality | OEE | Good | Rejects | Failures "
          "| Minor stops | MTTR (min) | MTBF (min) |\n|---|---|---|---|---|---|---|---|---|---|---|")


def to_markdown(a: Analysis, summary: str | None = None) -> str:
    lines = [
        "# OEE & Downtime Report",
        "",
        f"Window: **{a.start:%Y-%m-%d %H:%M}** → **{a.end:%Y-%m-%d %H:%M}**  ·  "
        f"minor-stop threshold: {a.micro_stop_s:.0f} s",
        "",
    ]
    if summary:
        lines += ["## Shift handover summary", "", summary.strip(), ""]
    lines += ["## Overall", "", HEADER.format("Machine")]
    lines += [_oee_row(r, r.machine) for r in a.overall]

    lines += ["", "## Loss waterfall (share of planned time)", ""]
    for r in a.overall:
        lines += [f"### {r.machine}", "", "```"]
        planned = r.planned_s or 1.0
        for key, secs in r.losses().items():
            lines.append(f"{LOSS_LABELS[key]:<26} {bar(secs / planned)} {100 * secs / planned:5.1f}%  "
                         f"({secs / 60:,.0f} min)")
        lines += ["```", ""]

    lines += ["## By shift", "", HEADER.format("Shift / machine")]
    lines += [_oee_row(r, f"{r.label} · {r.machine}") for r in a.by_shift]

    lines += ["", "## Downtime Pareto", ""]
    for machine, rows in a.pareto.items():
        lines += [f"### {machine}", "", "| Category | Reason | Stops | Minutes | Cum. % |",
                  "|---|---|---|---|---|"]
        lines += [f"| {p.category} | {p.reason} | {p.count} | {p.seconds / 60:.1f} | {p.cumulative_pct:.1f}% |"
                  for p in rows[:10]] or ["| – | no stops | 0 | 0 | – |"]
        lines.append("")

    warnings = [(r.machine, r.label, w) for r in a.overall + a.by_shift for w in r.warnings]
    if warnings:
        lines += ["## Data-quality warnings", ""]
        lines += [f"- **{m}** ({lbl}): {w}" for m, lbl, w in warnings]
        lines.append("")
    return "\n".join(lines)


def to_json(a: Analysis, summary: str | None = None) -> str:
    d = a.to_dict()
    if summary:
        d["summary"] = summary
    return json.dumps(d, indent=2, ensure_ascii=False)
