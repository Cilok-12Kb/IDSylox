"""Asisten mock (port dari Frontend/src/mocks/assistantReply.ts). Tidak memanggil LLM; tidak mengeksekusi aksi."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.mocks.assistant_templates import template_for

Json = dict[str, Any]
APPROVAL = "> Semua langkah memerlukan persetujuan analis. Asisten tidak menjalankan aksi apa pun."


def detect_intent(text: str) -> str:
    q = text.lower()
    if "false positive" in q or "salah deteksi" in q:
        return "false_positive"
    if "laporan" in q or "report" in q:
        return "report"
    if any(k in q for k in ("mitigasi", "mitigat", "block", "blokir")):
        return "mitigate"
    if any(k in q for k in ("jelaskan", "explain", "why", "kenapa")):
        return "explain"
    return "other"


def _steps_md(steps: list[Json]) -> str:
    out = []
    for i, st in enumerate(steps, 1):
        line = f"{i}. **{st['title']}** — {st['detail']}"
        if st.get("cmd"):
            line += f"\n\n```bash\n{st['cmd']}\n```\n"
        out.append(line)
    return "\n".join(out)


def _section(title: str, text: str) -> str:
    return f"## {title}\n{text}\n"


def _pct(n: float) -> str:
    return f"{n * 100:.1f}%"


def full_report(a: Json) -> str:
    t = template_for(a)
    return "\n".join(
        [
            f"# Incident Report: {a['attackClass']} dari {a['srcIp']}\n",
            _section(
                "Ringkasan",
                f"Alert `{a['id']}` diklasifikasikan **{a['attackClass']}** (severity **{a['severity']}**) dengan confidence **{_pct(a['confidence'])}**. {t['summary']}",
            ),
            _section("Kemungkinan Dampak", "\n".join(f"- {x}" for x in t["impact"])),
            _section("Indikator (IOC)", "\n".join(f"- {x}" for x in t["iocs"])),
            _section("Langkah Mitigasi", f"{_steps_md(t['steps'])}\n{APPROVAL}"),
            _section(
                "Rekomendasi Lanjutan", "\n".join(f"- {x}" for x in t["followups"])
            ),
        ]
    )


def _body(intent: str, a: Json | None, text: str) -> str:
    if a is None:
        return "Saya belum memiliki konteks alert. Buka asisten dari halaman detail alert.\n\n_(mock)_"
    t = template_for(a)
    if intent in ("report", "explain"):
        return full_report(a)
    if intent == "mitigate":
        return _section("Langkah Mitigasi", f"{_steps_md(t['steps'])}\n{APPROVAL}")
    if intent == "false_positive":
        low = a["confidence"] < 0.8
        verdict = (
            "relatif rendah, **kemungkinan false positive cukup besar**."
            if low
            else "tinggi, false positive **kurang mungkin**."
        )
        return _section(
            "Penilaian False Positive",
            f"Confidence model **{_pct(a['confidence'])}** — {verdict}\n\n- {t['fp']}\n- Cek apakah `{a['srcIp']}` adalah aset yang dikenal.\n- Bandingkan dengan probabilitas kelas lain di detail alert.\n\nBila terbukti salah, ubah status menjadi *False Positive*.",
        )
    return (
        f"Saya dapat membantu untuk alert `{a['id']}` ({a['attackClass']}). Pertanyaan Anda: “{text}”.\n\n"
        "Coba: **jelaskan alert**, **langkah mitigasi**, **buat laporan insiden**, atau **apakah ini false positive**."
    )


def build_reply(alert: Json | None, message: str) -> Json:
    intent = detect_intent(message)
    now = datetime.now(UTC)
    return {
        "message": {
            "id": f"msg-{int(now.timestamp() * 1000)}",
            "role": "assistant",
            "content": _body(intent, alert, message),
            "timestamp": now.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        },
        "reportable": alert is not None and intent in ("report", "explain"),
    }
