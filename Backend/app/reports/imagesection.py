"""Bagian citra Adaptive-Resolution: gambar asli 36x36 + legenda zona (i18n) + kurung zona di luar piksel."""

from __future__ import annotations

from reportlab.platypus import Flowable, KeepTogether, Paragraph, Table, TableStyle

from app.i18n import integer
from app.reports.flowimage import MARGIN, SCALE, ColorScale, PixelImage
from app.reports.labels import L
from app.reports.model import AlertSnapshot
from app.reports.sections import section
from app.reports.styles import CONTENT_W, STYLES
from app.reports.text import mono, plain

S = STYLES


def image_section(a: AlertSnapshot, lang: str) -> list[Flowable]:
    lab = L(lang)
    out: list[Flowable] = [*section(lab["image"])]
    if a.image is None or a.image_spec.lut is None:
        return [*out, Paragraph(plain(lab["image_none"], 160), S["italic"])]
    sp = a.image_spec
    px = f"{sp.rows}×{sp.cols}"
    bracket = lab["img_bracket"].format(px=sp.zone_pixels)
    img = PixelImage(a.image, sp, plain(bracket, 30).replace("&amp;", "&"))

    def line(key: str, **kw: object) -> Paragraph:
        return Paragraph(plain(lab[key].format(**kw), 200), S["cell"])

    legend = [
        Paragraph(plain(lab["image_note"], 200), S["small"]),
        line(
            "img_important",
            grid=sp.zone_grid,
            block=sp.block_size,
            n=integer(sp.n_important),
            px=sp.zone_pixels,
        ),
        line("img_regular", n=integer(sp.n_regular)),
        line("img_padding", n=integer(sp.n_padding)),
        Paragraph(
            f"{plain(lab['img_total'].format(n=integer(sp.n_features), px=px, cmap=sp.colormap), 200)}",
            S["cell"],
        ),
        ColorScale(sp.lut, 130, label=plain(lab["scale_value"], 12)),
    ]
    _ = mono
    width = sp.cols * SCALE + MARGIN
    t = Table([[img, legend]], colWidths=[width + 14, CONTENT_W - width - 14])
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (0, 0), 6),
            ]
        )
    )
    return [*out, KeepTogether([t])]
