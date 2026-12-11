"""B4.6: matriks fallback: semua reason x intent x bahasa; replay-safe; tanpa ground truth; bahasa tidak bercampur."""

from __future__ import annotations

import re
from typing import Any

import pytest

from app.i18n import t
from app.llm.base import SAFE_MESSAGES
from app.llm.fallback import KNOWN_REASONS, reason_text, template_answer
from app.llm.prompts import INTENTS
from tests.test_decimal_format import CTX

BLOCK = re.compile(
    r"ufw\s+(deny|reject|limit)\s+from|iptables\s+.*-s\s|\bblokir\b|block\s+(the\s+)?(source|ip)",
    re.IGNORECASE,
)
SENTINEL = "ZZ_GT_SENTINEL_Worms_7f3a"
CASES = [(r, False) for r in KNOWN_REASONS] + [
    ("quota", True)
]  # quota + daily_budget = kasus tambahan
ID_MARKERS = (
    "Ringkasan",
    "Penilaian",
    "Tindakan yang disarankan",
    "Jawaban template",
    "Belum ada alert",
)
EN_MARKERS = (
    "## Summary",
    "## Assessment",
    "## Recommended actions",
    "Template answer",
    "No alert is selected",
)


def build(intent: str, lang: str, reason: str, budget: bool, ctx: Any = CTX) -> str:
    return template_answer(
        None, None, intent, None, ctx=ctx, lang=lang, reason=reason, daily_budget=budget
    )


@pytest.mark.parametrize(("reason", "budget"), CASES)
@pytest.mark.parametrize("intent", INTENTS)
@pytest.mark.parametrize("lang", ["en", "id"])
def test_every_reason_intent_language_combination_is_valid_and_safe(
    reason: str, budget: bool, intent: str, lang: str
) -> None:
    text = build(intent, lang, reason, budget)
    assert text.startswith(
        t(lang, "chat_notice", reason=reason_text(reason, lang, budget))
    )
    assert "{" not in text and "}" not in text  # tidak ada placeholder yang tertinggal
    assert (
        not BLOCK.search(text) and "Incident Report" not in text and "IOC" not in text
    )
    assert SENTINEL not in text and "groundtruth" not in text.lower()
    assert t(lang, "chat_caveat_synth") in text  # replay: IP/timestamp bukan bukti
    if intent in {"mitigate", "false_positive"}:  # hanya langkah verifikasi di target
        assert "192.168.56.102" in text and "grep 192.168.56.110" not in text


@pytest.mark.parametrize("intent", INTENTS)
def test_language_picks_the_matching_template_and_never_mixes(intent: str) -> None:
    en, idn = (
        build(intent, "en", "disabled", False),
        build(intent, "id", "disabled", False),
    )
    assert en != idn
    assert not any(m in idn for m in EN_MARKERS)
    assert not any(m in en for m in ID_MARKERS)


def test_each_intent_keeps_its_own_structure_in_both_languages() -> None:
    marks = {
        "en": (
            "## Summary",
            "## Recommended actions",
            "## Assessment",
            "## What would confirm it",
        ),
        "id": (
            "## Ringkasan",
            "## Tindakan yang disarankan",
            "## Penilaian",
            "## Yang dapat mengonfirmasi",
        ),
    }
    for lang, (summary, actions, assess, confirm) in marks.items():
        explain, mitigate = (
            build("explain", lang, "busy", False),
            build("mitigate", lang, "busy", False),
        )
        fp, free = (
            build("false_positive", lang, "busy", False),
            build("free", lang, "busy", False),
        )
        assert summary in explain and summary not in mitigate and summary not in fp
        assert (
            actions in mitigate
            and assess in fp
            and confirm in fp
            and assess not in free
        )


def test_non_synthetic_data_may_mention_the_source_ip_only_as_a_review_step() -> None:
    sensor = {**CTX, "displayFieldsSynthetic": False}
    text = build("mitigate", "id", "timeout", False, sensor)
    assert (
        "sumber `192.168.56.110`" in text
        and "sudo ss -tn | grep 192.168.56.110" in text
    )
    assert (
        "bukan bukti" not in text and "firewall" in text.lower()
    )  # setelah persetujuan analis


def test_no_alert_unknown_reason_and_unknown_language_are_handled() -> None:
    for lang in ("en", "id"):
        assert t(lang, "chat_no_alert") in template_answer(
            None, None, "explain", None, lang=lang
        )
    odd = template_answer(
        None, None, "explain", None, ctx=CTX, lang="xx", reason="weird"
    )
    assert (
        t("en", "reason_unknown") in odd and "## Summary" in odd
    )  # bahasa tak dikenal -> en
    assert reason_text("quota", "id", True) == t("id", "reason_daily_budget")
    assert reason_text("quota", "id", False) == t("id", "reason_quota")


def test_template_never_embeds_upstream_error_text() -> None:
    text = build("explain", "en", "upstream_error", False)
    assert all(v not in text for v in SAFE_MESSAGES.values())
