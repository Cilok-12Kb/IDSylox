"""B4.6: kamus chat en/id: paritas kunci, placeholder sama, tanpa teks Inggris tertinggal di id, perintah shell utuh."""

from __future__ import annotations

import re
import string

from app.i18n import STRINGS, en_chat, id_chat
from app.llm.context import TTL_LIMITATION
from app.llm.fallback import KNOWN_REASONS

EN, ID = en_chat.CHAT, id_chat.CHAT
# Kata Inggris umum yang tidak boleh muncul di teks Indonesia (di luar perintah shell/kode/nama kelas).
ENGLISH_WORDS = re.compile(
    r"\b(the|and|this|that|with|from|should|because|please|review|check|unavailable|answer|"
    r"template answer|is|are|was|can|may|not|only|exist|samples|summary|assessment|actions|verify)\b",
    re.IGNORECASE,
)
KEEP_ENGLISH = {
    "chat_step_logs",
    "chat_step_ports",
    "chat_step_ports_port",
}  # berisi perintah shell


def fields(s: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(s) if f}


def test_chat_keys_are_identical_in_en_and_id() -> None:
    assert set(EN) == set(ID)
    assert all(
        k in STRINGS["en"] and k in STRINGS["id"] for k in EN
    )  # tergabung di kamus utama


def test_placeholders_are_identical_per_key() -> None:
    for k in EN:
        assert fields(EN[k]) == fields(ID[k]), k


def test_every_value_is_a_nonempty_distinct_translation() -> None:
    for k in EN:
        assert EN[k].strip() and ID[k].strip(), k
        if k not in {"chat_step_logs", "chat_step_ports", "chat_step_ports_port"}:
            assert EN[k] != ID[k], k  # id benar-benar diterjemahkan


def test_no_english_words_left_in_the_indonesian_templates() -> None:
    bad: dict[str, list[str]] = {}
    for k, v in ID.items():
        if k in KEEP_ENGLISH:
            continue
        prose = re.sub(
            r"`[^`]*`|\{[^}]*\}|\*\*.*?\*\*", " ", v
        )  # buang kode, placeholder, dan penanda tebal
        hits = [m.group(0) for m in ENGLISH_WORDS.finditer(prose)]
        if hits:
            bad[k] = hits
    assert not bad, bad


def test_shell_commands_and_lab_label_are_kept_verbatim_in_both_languages() -> None:
    for d in (EN, ID):
        assert (
            "sudo journalctl --since" in d["chat_step_logs"]
            and "{lab}" in d["chat_step_logs"]
        )
        assert (
            "`sudo ss -tulpn`" in d["chat_step_ports"]
            and "`sudo ss -tn | grep {ip}`" in d["chat_step_conn"]
        )


def test_replay_safe_wording_is_present_in_both_languages() -> None:
    assert (
        "not evidence" in EN["chat_ip_display"]
        and "bukan bukti" in ID["chat_ip_display"]
    )
    assert "not observed evidence" in EN["chat_caveat_synth"]
    assert "bukan bukti yang teramati" in ID["chat_caveat_synth"]


def test_ttl_note_matches_the_note_the_context_builds() -> None:
    assert (
        EN["chat_ttl"] == TTL_LIMITATION
    )  # satu sumber kebenaran isi; id adalah terjemahannya
    assert "TTL" in ID["chat_ttl"]


def test_every_known_reason_has_a_short_text_in_both_languages() -> None:
    for r in KNOWN_REASONS:
        if r == "quota":
            continue
        assert f"reason_{r}" in STRINGS["en"] and f"reason_{r}" in STRINGS["id"], r
    assert "reason_daily_budget" in EN and "reason_unknown" in STRINGS["en"]
    assert set(KNOWN_REASONS) == {
        "disabled", "not_configured", "local_unavailable", "model_missing", "busy",
        "timeout", "quota", "upstream_error", "auth_error", "blocked", "invalid_output",
    }  # fmt: skip
