"""Resume replay: posisi baris CSV yang SUDAH ter-flush disimpan di tabel counters.

- `replay_cursor` = jumlah baris yang sudah diproses dan ter-flush (indeks absolut berikutnya). Ditulis oleh
  AlertWriter dalam transaksi batch yang SAMA dengan alert/agregat, jadi tidak pernah mendahului data (crash tidak
  melewatkan baris; paling banter baris yang belum ter-flush diproses ulang).
- `replay_fingerprint` = 60 bit pertama sha256(nama berkas, ukuran, isi, seed). Berkas/seed berubah -> urutan baris
  berbeda -> posisi lama tidak bermakna -> mulai dari awal (log info).
- REPLAY_RESET_ON_START=true: mulai dari awal. ID alert/flow TIDAK pernah direset (penghitung terpisah).
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

from app.services.alert_repo import AlertRepo

logger = logging.getLogger("idsylox.replay.resume")
CURSOR = "replay_cursor"
FINGERPRINT = "replay_fingerprint"
FP_HEX = 15  # 60 bit: muat di INTEGER signed 64-bit


@dataclass(frozen=True)
class ResumePlan:
    start: int  # indeks absolut baris berikutnya (0 = dari awal, dengan prefill)
    fingerprint: int
    reason: str  # fresh | resumed | reset | changed


def fingerprint(path: Path, seed: int) -> int:
    h = hashlib.sha256()
    h.update(f"{path.name}|{path.stat().st_size}|{seed}|".encode())
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return int(h.hexdigest()[:FP_HEX], 16)


def plan_resume(repo: AlertRepo, path: Path, seed: int, reset: bool) -> ResumePlan:
    """Tentukan posisi awal dan (bila perlu) tulis ulang posisi/fingerprint. Sinkron (blokir): panggil lewat thread."""
    fp = fingerprint(path, seed)
    cursor, saved_fp = repo.read_resume(CURSOR, FINGERPRINT)
    if reset:
        logger.info(
            "REPLAY_RESET_ON_START=true: replay dimulai dari awal (ID tetap berlanjut)"
        )
        repo.write_resume(CURSOR, 0, FINGERPRINT, fp)
        return ResumePlan(0, fp, "reset")
    if saved_fp is None:
        repo.write_resume(CURSOR, 0, FINGERPRINT, fp)
        return ResumePlan(0, fp, "fresh")
    if saved_fp != fp:
        logger.info(
            "CSV replay/seed berubah (%s): posisi tersimpan diabaikan, mulai dari awal",
            path.name,
        )
        repo.write_resume(CURSOR, 0, FINGERPRINT, fp)
        return ResumePlan(0, fp, "changed")
    logger.info("replay dilanjutkan dari baris %d (%s)", cursor, path.name)
    return ResumePlan(cursor, fp, "resumed")
