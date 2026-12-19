"""Command-line interface: `python -m oee_analyzer {sample,analyze}`."""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from .logs import load_counts, load_states, save_counts, save_states
from .oee import DEFAULT_MICRO_STOP_S, analyze
from .report import to_json, to_markdown
from .shifts import DEFAULT_SHIFTS, Shift
from .simulator import ideal_cycles, simulate
from .summary import summarize


def parse_ideal(values: list[str]) -> dict[str, float] | float:
    """'1.2' applies to all machines; 'SORTER-01=1.0' sets one machine."""
    if len(values) == 1 and "=" not in values[0]:
        return float(values[0])
    out: dict[str, float] = {}
    for v in values:
        name, _, sec = v.partition("=")
        if not sec:
            raise argparse.ArgumentTypeError(f"bad --ideal-cycle {v!r}, use MACHINE=SECONDS")
        out[name.strip()] = float(sec)
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="oee_analyzer",
                                description="OEE, Six Big Losses and downtime Pareto from PLC state logs")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("sample", help="generate a synthetic 2-machine sorting-line log")
    s.add_argument("outdir", type=Path)
    s.add_argument("--hours", type=float, default=24)
    s.add_argument("--seed", type=int, default=7)
    s.add_argument("--start", default="2026-12-18T06:00:00")

    a = sub.add_parser("analyze", help="compute OEE report from states.csv + counts.csv")
    a.add_argument("states", type=Path)
    a.add_argument("counts", type=Path)
    a.add_argument("--ideal-cycle", nargs="+", default=None,
                   help="seconds per part: one value for all, or MACHINE=SECONDS ... "
                        "(defaults to the sample line's values)")
    a.add_argument("--micro-stop", type=float, default=DEFAULT_MICRO_STOP_S,
                   help="DOWN/IDLE stops shorter than this many seconds count as minor stops")
    a.add_argument("--shift", action="append", default=None,
                   help="shift spec NAME=HH:MM-HH:MM (repeatable); default A/B/C 06-14-22")
    a.add_argument("--start"); a.add_argument("--end")
    a.add_argument("--format", choices=["md", "json"], default="md")
    a.add_argument("--no-llm", action="store_true", help="never call Claude")
    a.add_argument("-o", "--output", type=Path)

    args = p.parse_args(argv)
    if args.cmd == "sample":
        args.outdir.mkdir(parents=True, exist_ok=True)
        states, counts = simulate(datetime.fromisoformat(args.start), args.hours, args.seed)
        save_states(states, args.outdir / "states.csv")
        save_counts(counts, args.outdir / "counts.csv")
        print(f"wrote {len(states)} state events and {len(counts)} count events to {args.outdir}")
        return 0

    try:
        ideal = parse_ideal(args.ideal_cycle) if args.ideal_cycle else ideal_cycles()
        shifts = [Shift.parse(x) for x in args.shift] if args.shift else DEFAULT_SHIFTS
        result = analyze(load_states(args.states), load_counts(args.counts), ideal,
                         start=datetime.fromisoformat(args.start) if args.start else None,
                         end=datetime.fromisoformat(args.end) if args.end else None,
                         shifts=shifts, micro_stop_s=args.micro_stop)
    except (ValueError, OSError, argparse.ArgumentTypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    summary, source = summarize(result, use_llm=not args.no_llm)
    text = to_json(result, summary) if args.format == "json" else to_markdown(result, summary)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"report written to {args.output} (summary: {source})")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
