"""Isi laporan: summary, evidence, aksi, verifikasi, keterbatasan, timeline, catatan analis, evaluasi replay."""

from __future__ import annotations

from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.llm.schemas import IncidentReport
from app.reports.fonts import SANS_B
from app.reports.labels import L
from app.reports.model import AlertSnapshot
from app.reports.sections import section
from app.reports.styles import CONTENT_W, LINE, PANEL, STYLES
from app.reports.text import mono, plain, rich

S = STYLES
LAB_TAG = "[lab environment]"


def summary_block(r: IncidentReport, lang: str) -> list[Flowable]:
    lab = L(lang)
    out = [
        *section(lab["summary"]),
        Paragraph(rich(r.title, 140), S["cellb"]),
        Spacer(1, 2),
        Paragraph(rich(r.summary, 1500), S["body"]),
    ]
    if r.affectedHosts:
        out += [
            Spacer(1, 3),
            Paragraph(
                f"{plain(lab['hosts'])}: "
                + ", ".join(mono(h, 40) for h in r.affectedHosts[:10]),
                S["cell"],
            ),
        ]
    return out


def evidence_block(r: IncidentReport, lang: str) -> list[Flowable]:
    lab = L(lang)
    out = [*section(lab["evidence"])]
    for e in r.evidence[:12]:
        name = lab.get(f"ev_{e.source}", e.source)  # label manusiawi, bukan snake_case
        out.append(
            Paragraph(
                f'<font name="{SANS_B}">{plain(name, 40)}</font>  {rich(e.description, 600)}',
                S["li"],
            )
        )
    return out


def actions_block(r: IncidentReport, lang: str) -> list[Flowable]:
    lab = L(lang)
    out = [*section(lab["actions"])]
    for i, a in enumerate(sorted(r.recommendedActions, key=lambda x: x.order)[:10], 1):
        tag = (
            f'<font name="{SANS_B}" color="#0891B2">{LAB_TAG}</font> '
            if (a.labEnvironment or LAB_TAG in a.action)
            else ""
        )
        action = a.action.replace(LAB_TAG, "").strip()
        out.append(
            Paragraph(
                f'<b>{i}.</b> {tag}{rich(action, 600)}<br/><font color="#475569">{rich(a.rationale, 600)}</font>',
                S["li"],
            )
        )
    out.append(Paragraph(plain(lab["approval"], 160), S["italic"]))
    return out


def limitations_block(r: IncidentReport, lang: str) -> list[Flowable]:
    lab = L(lang)
    return [
        *section(lab["limitations"]),
        Paragraph(rich(r.modelLimitations, 1500), S["body"]),
    ]


def timeline_block(r: IncidentReport, lang: str) -> list[Flowable]:
    lab = L(lang)
    rows = [
        [
            Paragraph(mono(t.time, 40), S["cell"]),
            Paragraph(rich(t.event, 300), S["cell"]),
        ]
        for t in r.timeline[:20]
    ]
    out: list[Flowable] = [*section(lab["timeline"])]
    if rows:
        t = Table(rows, colWidths=[52 * mm, CONTENT_W - 52 * mm])
        t.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.25, LINE),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        out.append(t)
    return out


def notes_block(r: IncidentReport, lang: str) -> list[Flowable]:
    """Kotak kosong bergaris untuk ditulis tangan/diisi nanti (analystNotes dari server selalu kosong)."""
    lab = L(lang)
    lines = Table([[""]] * 6, colWidths=[CONTENT_W], rowHeights=[6.3 * mm] * 6)
    lines.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE),
                ("BOX", (0, 0), (-1, -1), 0.8, LINE),
            ]
        )
    )
    body: list[Flowable] = (
        [Paragraph(rich(r.analystNotes, 1000), S["body"])]
        if r.analystNotes
        else [lines]
    )
    return [KeepTogether([*section(lab["notes"]), *body])]


def evaluation_block(a: AlertSnapshot, lang: str) -> list[Flowable]:
    """HANYA replay. Ground truth tidak ada di dunia nyata dan tidak pernah dilihat LLM."""
    if a.data_source != "replay" or a.ground_truth is None:
        return []
    lab = L(lang)
    ok = a.ground_truth == a.predicted_class
    verdict = lab["yes"] if ok else lab["no"]
    color = "#166534" if ok else "#B91C1C"
    t = Table(
        [
            [
                Paragraph(plain(lab["ground_truth"]), S["label"]),
                Paragraph(f"<b>{plain(a.ground_truth, 40)}</b>", S["cell"]),
                Paragraph(plain(lab["predicted"]), S["label"]),
                Paragraph(f"<b>{plain(a.predicted_class, 40)}</b>", S["cell"]),
                Paragraph(plain(lab["model_correct"]), S["label"]),
                Paragraph(
                    f'<font name="{SANS_B}" color="{color}">{plain(verdict)}</font>',
                    S["cell"],
                ),
            ]
        ],
        colWidths=[24 * mm, 30 * mm, 24 * mm, 30 * mm, 26 * mm, None],
    )
    t.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.8, LINE),
                ("BACKGROUND", (0, 0), (-1, -1), PANEL),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return [
        KeepTogether(
            [
                *section(lab["evaluation"]),
                t,
                Spacer(1, 3),
                Paragraph(plain(lab["eval_note"], 260), S["italic"]),
            ]
        )
    ]
