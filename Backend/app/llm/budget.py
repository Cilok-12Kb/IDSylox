"""Pemangkasan konteks agar prompt muat di num_ctx (hanya relevan untuk provider lokal)."""

from __future__ import annotations

from collections.abc import Callable

from app.llm.prompts import ChatTurn, estimate_tokens

Build = Callable[[list[ChatTurn], int], list[ChatTurn]]


def fit_prompt(
    system: str, build: Build, history: list[ChatTurn], budget: int | None
) -> tuple[list[ChatTurn], list[str]]:
    """Bangun giliran dan pangkas berurutan sampai muat `budget`.

    Urutan: riwayat chat lama -> kontribusi heuristik 8->5 -> probabilitas top-3 -> top-2.
    `build(history, level)` membuat giliran (level 0/1/2 = konteks penuh/heuristik 5/+top-2).
    Mengembalikan (turns, langkah pemangkasan untuk log).
    """
    steps: list[str] = []
    turns = build(history, 0)
    if budget is None or estimate_tokens(system, turns) <= budget:
        return turns, steps
    hist = list(history)
    while hist and estimate_tokens(system, turns) > budget:
        hist = hist[2:]  # buang giliran paling lama (user + jawaban)
        turns = build(hist, 0)
    if len(hist) != len(history):
        steps.append(f"history {len(history) // 2}->{len(hist) // 2}")
    for level, label in ((1, "heuristic 8->5"), (2, "top3->top2")):
        if estimate_tokens(system, turns) <= budget:
            break
        turns = build(hist, level)
        steps.append(label)
    return turns, steps
