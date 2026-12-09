"""Buat contoh PDF laporan dari data replay ASLI (1 alert benar = en, 1 salah = id) ke ../docs/samples/.

Jalankan (dari folder Backend, venv aktif):  python scripts/make_sample_reports.py
Tidak memanggil LLM. Laporan = TEMPLATE server (build_template_report) untuk bahasa yang diminta; bagian
server lain (citra, keandalan, timeline, evaluasi) berasal dari data replay asli.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
os.environ.update(
    {"LIVE_SOURCE": "replay", "REPLAY_INTERVAL_SEC": "3600", "LLM_PROVIDER": "none"}
)

from app.core.config import get_settings
from app.llm.context import build_alert_context
from app.main import create_app
from app.ml.runtime import runtime
from app.reports.model import ReportMeta
from app.reports.pdf import render_incident_pdf
from app.reports.snapshot import build_snapshot
from app.reports.template import build_template_report

OUT = BACKEND.parent / "docs" / "samples"


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    from fastapi.testclient import TestClient

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("sample_*.pdf"):
        old.unlink()
    get_settings.cache_clear()
    with TestClient(create_app()) as c:
        store = c.app.state.store
        truth = {a["id"]: store.extras[a["flowId"]].ground_truth for a in store.alerts}
        right = next(a for a in store.alerts if truth[a["id"]] == a["attackClass"])
        wrong = next(a for a in store.alerts if truth[a["id"]] != a["attackClass"])
        for tag, a, lang in (("benar", right, "en"), ("salah", wrong, "id")):
            ctx = build_alert_context(store, a["id"], runtime.pipeline)
            snap = build_snapshot(store, a["id"], runtime.pipeline, ctx)
            assert ctx is not None and snap is not None
            reason = "local_unavailable"
            report = build_template_report(ctx, a, lang, reason)
            meta = ReportMeta(
                incident_id="INC-0002",
                version=1,
                created_at=datetime.now(UTC),
                created_by="sample",
                ai_generated=False,
                fallback_reason=reason,
                language=lang,
            )
            pdf = render_incident_pdf(report, snap, meta)
            path = OUT / f"sample_{lang}_{tag}_{a['attackClass']}_{a['id']}.pdf"
            path.write_bytes(pdf)
            print(
                f"{path.name}: {len(pdf) / 1024:.0f} KB  predicted={a['attackClass']} truth={truth[a['id']]} "
                f"lang={lang}"
            )


if __name__ == "__main__":
    main()
