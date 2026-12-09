"""Citra Adaptive-Resolution 36x36 ASLI untuk PDF.

Citra dibuat dengan `app.ml.image.to_images` (pixel_source_index + LUT viridis; logika TIDAK diubah), lalu
diperbesar nearest-neighbour oleh kode ini (setiap piksel = kotak persegi bulat). Tidak ada smoothing dan
tidak ada overlay di atas piksel; zona penting digambar sebagai bingkai di LUAR citra.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Flowable

from app.reports.fonts import SANS
from app.reports.model import ImageSpec

SCALE = (
    5  # 36 * 5 = 180 pt (±180 px sesuai spesifikasi), kelipatan bulat -> piksel tajam
)
UPSCALE = 8  # resolusi bitmap tertanam: 36 * 8 = 288 px per sisi (nearest-neighbour)


@lru_cache
def load_image_spec(root: str) -> ImageSpec:
    """Baca image_config.json + LUT dari artefak (bukan hardcode)."""
    base = Path(root)
    cfg: dict[str, Any] = json.loads(
        (base / "image_config.json").read_text(encoding="utf-8")
    )
    lut = np.load(base / cfg["colormap_lut_file"], allow_pickle=False)
    return ImageSpec(
        rows=int(cfg["img_rows"]),
        cols=int(cfg["img_cols"]),
        colormap=str(cfg["colormap"]),
        n_features=int(cfg["n_features"]),
        block_size=int(cfg["block_size"]),
        zone_grid=int(cfg["important_zone_grid_size"]),
        zone_pixels=int(cfg["important_zone_pixels"]),
        n_important=int(cfg["n_important_features"]),
        n_regular=int(cfg["n_regular_features"]),
        n_padding=int(cfg["n_padding_pixels"]),
        lut=lut,
    )


def render_alert_image(features: np.ndarray, art: Any) -> np.ndarray:
    """(736,) -> (36, 36, 3) uint8 memakai pipeline backend yang sama dengan inferensi."""
    from app.ml.image import to_images

    return to_images(np.asarray(features, dtype=np.float32).reshape(1, -1), art)[0]


MARGIN = 14  # ruang di LUAR citra (kiri & atas) untuk kurung zona penting; piksel tidak pernah tertutup


class PixelImage(Flowable):
    """Gambar piksel nearest-neighbour (kelipatan bulat, tanpa interpolasi) + kurung zona di LUAR piksel.

    Zona penting = `zone_pixels` x `zone_pixels` piksel di kiri-atas. Penanda berupa kurung siku di margin atas
    (rentang x 0..24) dan margin kiri (rentang y 0..24) dengan label; tidak ada garis di atas piksel.
    """

    def __init__(
        self,
        rgb: np.ndarray,
        spec: ImageSpec,
        bracket_label: str = "",
        scale: float = SCALE,
    ) -> None:
        super().__init__()
        self.rgb, self.spec, self.scale, self.label = rgb, spec, scale, bracket_label
        self.img_w, self.img_h = spec.cols * scale, spec.rows * scale
        self.width, self.height = self.img_w + MARGIN, self.img_h + MARGIN

    def draw(self) -> None:
        c, s = self.canv, self.scale
        c.saveState()
        ox, oy = (
            MARGIN,
            0,
        )  # citra di kanan-bawah; margin kiri & atas kosong untuk kurung
        big = Image.fromarray(
            np.ascontiguousarray(self.rgb, dtype=np.uint8), "RGB"
        ).resize(
            (self.rgb.shape[1] * UPSCALE, self.rgb.shape[0] * UPSCALE),
            Image.Resampling.NEAREST,
        )
        c.drawImage(
            ImageReader(big), ox, oy, width=self.img_w, height=self.img_h, mask=None
        )
        zone = self.spec.zone_pixels * s
        c.setStrokeColor(colors.HexColor("#0891B2"))
        c.setFillColor(colors.HexColor("#0E7490"))
        c.setLineWidth(0.9)
        top = self.img_h + 5  # kurung atas: di atas tepi citra
        c.line(ox, top, ox + zone, top)
        c.line(ox, top, ox, top - 3)
        c.line(ox + zone, top, ox + zone, top - 3)
        left = (
            ox - 5
        )  # kurung kiri: di kiri tepi citra, tepat di rentang y zona (atas citra)
        c.line(left, self.img_h, left, self.img_h - zone)
        c.line(left, self.img_h, left + 3, self.img_h)
        c.line(left, self.img_h - zone, left + 3, self.img_h - zone)
        if self.label:
            c.setFont(SANS, 6.3)
            c.drawString(ox + 2, top + 2, self.label)
        c.restoreState()


class ColorScale(Flowable):
    """Skala warna viridis 0 -> 1 (dari LUT artefak) dengan label ujung."""

    def __init__(
        self,
        lut: np.ndarray,
        width: float = 120,
        height: float = 8,
        label: str = "value",
    ) -> None:
        super().__init__()
        self.lut, self.width, self.height, self.label = lut, width, height, label

    def draw(self) -> None:
        c, n = self.canv, len(self.lut)
        step = self.width / 64
        for i in range(64):
            r, g, b = (int(v) for v in self.lut[min(n - 1, int(i / 64 * n))])
            c.setFillColorRGB(r / 255, g / 255, b / 255)
            c.setStrokeColorRGB(r / 255, g / 255, b / 255)
            c.setLineWidth(0.2)
            c.rect(i * step, 0, step, self.height, stroke=1, fill=1)
        c.setFillColor(colors.HexColor("#475569"))
        c.setFont(SANS, 6.5)
        c.drawString(0, -8, "0")
        c.drawRightString(self.width, -8, "1")
        c.drawCentredString(self.width / 2, -8, self.label)
