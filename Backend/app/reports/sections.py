"""Bagian alert & keandalan PDF. Setiap teks dinamis lewat app.reports.text."""

from __future__ import annotations

from typing import Any

from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Paragraph, Spacer, Table, TableStyle

from app.i18n import integer, num
from app.reports.fonts import MONO, SANS, SANS_B
from app.reports.labels import L, flag_message
from app.reports.model import AlertSnapshot
from app.reports.styles import (
    ACCENT,
    CONTENT_W,
    INK,
    LINE,
    MUTED,
    PANEL,
    SEVERITY_COLORS,
    STYLES,
)
from app.reports.text import mono, plain

Json = dict[str, Any]
S = STYLES


class Rule(Flowable):
    """Garis pemisah tipis di bawah judul bagian."""

    def __init__(self) -> None:
        super().__init__()
        self.width, self.height = CONTENT_W, 0.6
        self.keepWithNext = True  # judul + garis tidak boleh terpisah dari isi bagian

    def wrap(self, *_: float) -> tuple[float, float]:
        return self.width, 4

    def draw(self) -> None:
        self.canv.setStrokeColor(LINE)
        self.canv.setLineWidth(0.6)
        self.canv.line(0, 2, self.width, 2)


def section(title: str) -> list[Flowable]:
    return [Paragraph(plain(title, 80), S["h2"]), Rule()]


def kv(rows: list[tuple[str, str]]) -> Table:
    data = [
        [Paragraph(plain(k, 40), S["label"]), Paragraph(v, S["cell"])] for k, v in rows
    ]
    t = Table(data, colWidths=[28 * mm, None])
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return t


class ProbBars(Flowable):
    """Bar horizontal sederhana untuk top-3 probabilitas."""

    def __init__(self, items: list[tuple[str, float]], width: float = 78 * mm) -> None:
        super().__init__()
        self.items, self.width, self.height = items, width, max(1, len(items)) * 13

    def draw(self) -> None:
        c = self.canv
        for i, (name, p) in enumerate(self.items):
            y = self.height - (i + 1) * 13 + 2
            c.setFont(SANS, 7.5)
            c.setFillColor(INK)
            c.drawString(0, y + 1.5, name[:16])
            bx, bw = 24 * mm, self.width - 24 * mm - 24
            c.setFillColor(PANEL)
            c.rect(bx, y, bw, 7, stroke=0, fill=1)
            c.setFillColor(ACCENT)
            c.rect(bx, y, max(0.5, bw * max(0.0, min(1.0, p))), 7, stroke=0, fill=1)
            c.setFillColor(MUTED)
            c.setFont(MONO, 7)
            c.drawString(bx + bw + 3, y + 1.5, f"{p * 100:.1f}%")


def _sev_markup(severity: str, lab: dict[str, str], color: Any) -> str:
    name = plain(lab.get("sev_" + severity, severity.upper()), 12)
    return f'<font name="{SANS_B}" color="#{color.hexval()[2:]}">{name}</font>'


def alert_section(a: AlertSnapshot, lang: str) -> list[Flowable]:
    lab = L(lang)
    f = a.flow
    sev = SEVERITY_COLORS.get(a.severity, INK)
    flow = (
        f"{mono(f.get('srcIp', '?'))}:{mono(f.get('srcPort', '?'))}  →  "
        f"{mono(f.get('dstIp', '?'))}:{mono(f.get('dstPort', '?'))}"
    )
    # Arah IN_*/OUT_*: dokumentasi NetFlow (nProbe) mendefinisikan IN_BYTES/IN_PKTS = "Incoming flow bytes/packets
    # (src->dst)" dan OUT_BYTES/OUT_PKTS = arah sebaliknya (dst->src); DURATION_IN/OUT & TCP_WIN_*_IN/OUT memakai
    # konvensi sama (IN = client->server). Maka IN = sumber->tujuan flow, OUT = tujuan->sumber.
    traffic = (
        f"{plain(lab['protocol'])} {plain(f.get('protocol', '?'))}  ·  "
        f"{plain(lab['dir_fwd'])} {mono(integer(f.get('inBytes', 0)))} {plain(lab['unit_bytes'])} / "
        f"{mono(integer(f.get('inPkts', 0)))} {plain(lab['unit_pkts'])}  ·  "
        f"{plain(lab['dir_rev'])} {mono(integer(f.get('outBytes', 0)))} {plain(lab['unit_bytes'])} / "
        f"{mono(integer(f.get('outPkts', 0)))} {plain(lab['unit_pkts'])}  ·  "
        f"{mono(integer(f.get('durationMs', 0)))} ms"
    )
    src = plain(a.data_source) + (
        f" — {plain(lab['synthetic'], 80)}" if a.synthetic else ""
    )
    left = kv(
        [
            (
                lab["predicted"],
                f'<font name="{SANS_B}">{plain(a.predicted_class, 40)}</font>',
            ),
            (lab["confidence"], mono(f"{a.confidence * 100:.1f}%")),
            (lab["severity"], _sev_markup(a.severity, lab, sev)),
            (
                "Alert",
                f"{mono(a.alert_id)}  ·  {plain(lab.get('st_' + a.status, a.status), 20)}",
            ),
        ]
    )
    right = [
        Paragraph(plain(lab["top3"], 40), S["label"]),
        ProbBars(a.top3 or [(a.predicted_class, a.confidence)]),
    ]
    top = Table([[left, right]], colWidths=[CONTENT_W * 0.52, CONTENT_W * 0.48])
    top.setStyle(
        TableStyle(
            [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]
        )
    )
    return [
        *section(lab["alert"]),
        top,
        Spacer(1, 3),
        kv([(lab["flow"], flow), (lab["traffic"], traffic), (lab["source"], src)]),
    ]


def reliability_section(a: AlertSnapshot, lang: str) -> list[Flowable]:
    lab = L(lang)
    r: Json = a.reliability
    m = r.get("metrics")
    out: list[Flowable] = [*section(lab["reliability"])]
    if m:
        rows = [
            [
                lab["th_class"],
                lab["th_precision"],
                lab["th_recall"],
                lab["th_f1"],
                lab["th_prauc"],
                lab["th_support"],
            ],
            [
                m["class"],
                num(m["precision"], lang),
                num(m["recall"], lang),
                num(m["f1"], lang),
                num(m["prAuc"], lang),
                integer(m["support"], lang),
            ],
        ]
        t = Table(
            [
                [
                    Paragraph(plain(c, 20), S["cellb"] if i == 0 else S["cell"])
                    for c in row
                ]
                for i, row in enumerate(rows)
            ],
            colWidths=[CONTENT_W / 6] * 6,
        )
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PANEL),
                    ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                    ("INNERGRID", (0, 0), (-1, -1), 0.25, LINE),
                ]
            )
        )
        out += [Paragraph(plain(lab["metrics"], 60), S["label"]), t, Spacer(1, 4)]
    flags = r.get("flags") or []
    if not flags:
        out.append(Paragraph(plain(lab["no_flags"], 80), S["italic"]))
    for fl in flags:
        mark = "!" if fl["level"] == "warn" else "i"
        out.append(
            Paragraph(
                f'<font name="{SANS_B}">{mark}</font>  {plain(flag_message(fl["code"], lang, **fl["params"]), 260)}',
                S["li"],
            )
        )
    return out
