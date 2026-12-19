"""Shift-handover summary: Claude when ANTHROPIC_API_KEY is set, rules otherwise."""
from __future__ import annotations

import json
import os

from .oee import Analysis
from .report import LOSS_LABELS

MODEL = "claude-opus-5-5"

ADVICE = {
    "breakdowns": "run a 5-Why on the top breakdown reason and check spare-parts stock",
    "setup_adjustments": "apply SMED: move changeover steps to external time and standardise cleaning",
    "idle_starved_blocked": "balance the line: check upstream feed and downstream buffer capacity",
    "minor_stops": "minor stops add up: inspect guides/sensors at the jam point and log micro-stop causes",
    "reduced_speed": "compare actual vs nameplate rate; check drive set-points and operator speed overrides",
    "quality_rejects": "review reject samples with QA and verify sensor / vision calibration",
}

WORLD_CLASS = {"availability": 0.90, "performance": 0.95, "quality": 0.99, "oee": 0.85}


def offline_summary(a: Analysis) -> str:
    """Deterministic rule-based handover note."""
    out: list[str] = []
    for r in a.overall:
        losses = {k: v for k, v in r.losses().items() if k != "fully_productive"}
        worst = max(losses, key=losses.get)
        planned = r.planned_s or 1.0
        weakest = min(("availability", "performance", "quality"), key=lambda k: getattr(r, k) / WORLD_CLASS[k])
        top = a.pareto.get(r.machine, [])
        top_txt = (f"; top stop reason **{top[0].reason}** ({top[0].seconds / 60:.0f} min, {top[0].count}×)"
                   if top else "")
        out.append(
            f"- **{r.machine}** — OEE {r.oee:.1%} (world class ≈ 85%). Weakest factor: {weakest} "
            f"{getattr(r, weakest):.1%}. Biggest loss: {LOSS_LABELS[worst].lower()} "
            f"({losses[worst] / planned:.1%} of planned time){top_txt}. Action: {ADVICE[worst]}.")
    shifts = [s for s in a.by_shift if s.planned_s > 0]
    if shifts:
        best = max(shifts, key=lambda s: s.oee)
        worst_s = min(shifts, key=lambda s: s.oee)
        out.append(f"- Best shift: {best.label} on {best.machine} ({best.oee:.1%}); "
                   f"worst: {worst_s.label} on {worst_s.machine} ({worst_s.oee:.1%}).")
    return "\n".join(out)


def claude_summary(a: Analysis) -> str:
    import anthropic  # imported lazily so offline use needs no SDK setup

    data = a.to_dict()
    data["by_shift"] = data["by_shift"][:24]
    prompt = (
        "You are a production/maintenance engineer writing a shift-handover note for a "
        "recycling plant. Using the OEE analysis JSON below, write 4-7 concise Markdown "
        "bullet points: per machine the OEE, the dominant loss and its top reason, one "
        "concrete corrective action, and any data-quality warning. Quote numbers from the "
        "data; do not invent causes that are not in it.\n\n" + json.dumps(data))
    client = anthropic.Anthropic()
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        output_config={"effort": "low"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("model declined the request")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise RuntimeError("empty response")
    return text


def summarize(a: Analysis, use_llm: bool = True) -> tuple[str, str]:
    """Return (summary, source) where source is 'claude' or 'offline'."""
    if use_llm and os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return claude_summary(a), "claude"
        except Exception as exc:  # network, auth, rate limit... never break the report
            return offline_summary(a) + f"\n\n_(Claude unavailable: {type(exc).__name__}; rule-based summary shown)_", "offline"
    return offline_summary(a), "offline"
