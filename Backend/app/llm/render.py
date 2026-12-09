"""Render IncidentReport ke markdown (dipakai UI lama yang menampilkan field `report`)."""

from __future__ import annotations

from app.llm.schemas import IncidentReport


def report_markdown(r: IncidentReport) -> str:
    lines = [
        f"# {r.title}",
        "",
        "> AI-generated — review before use.",
        "",
        "## Summary",
        r.summary,
        "",
        f"**Severity:** {r.severity}",
        "",
        "## Timeline",
    ]
    lines += [f"- `{t.time}` — {t.event}" for t in r.timeline]
    lines += ["", "## Affected hosts"]
    lines += [f"- {h}" for h in r.affectedHosts] or ["- (none identified)"]
    lines += ["", "## Evidence"]
    lines += [f"- **{e.source}**: {e.description}" for e in r.evidence]
    lines += ["", "## Recommended actions"]
    for a in sorted(r.recommendedActions, key=lambda x: x.order):
        tag = "[lab environment] " if a.labEnvironment else ""
        lines.append(f"{a.order}. {tag}{a.action} — _{a.rationale}_")
    lines += [
        "",
        "## Model limitations",
        r.modelLimitations,
        "",
        "> Every step needs analyst approval. The assistant does not execute any action.",
    ]
    if r.analystNotes:
        lines += ["", "## Analyst notes", r.analystNotes]
    return "\n".join(lines)
