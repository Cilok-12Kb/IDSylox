"""Templat balasan asisten mock (port dari Frontend/src/mocks/assistantTemplates.ts)."""

from __future__ import annotations

from typing import Any

Json = dict[str, Any]


def _block(a: Json) -> Json:
    ip = a["srcIp"]
    return {
        "title": f"Blokir sementara {ip}",
        "detail": "Tolak lalu lintas masuk dari sumber (perlu persetujuan analis).",
        "cmd": f"sudo ufw deny from {ip} to any\n# atau dengan iptables:\nsudo iptables -I INPUT -s {ip} -j DROP",
    }


def template_for(a: Json) -> Json:
    cls, port, proto = a["attackClass"], a["dstPort"], a["protocol"].lower()
    src, dst = a["srcIp"], a["dstIp"]
    if cls == "DoS":
        return {
            "summary": "Pola flow berpaket sangat sedikit dan berdurasi pendek dalam volume tinggi, khas serangan penolakan layanan.",
            "impact": [
                "Layanan pada port target melambat atau tidak merespons.",
                "Antrean koneksi (SYN backlog) dan CPU server dapat habis.",
            ],
            "iocs": [
                f"Sumber: `{src}`",
                f"Target: `{dst}:{port}` ({a['protocol']})",
                "Lonjakan flow per detik dari satu sumber",
                "Rasio paket keluar ≈ 0 (tanpa balasan)",
            ],
            "steps": [
                _block(a),
                {
                    "title": "Batasi laju koneksi baru ke port target",
                    "detail": "Rate-limit untuk meredam banjir koneksi.",
                    "cmd": f"sudo ufw limit {port}/{proto}",
                },
                {
                    "title": "Aktifkan SYN cookies",
                    "detail": "Melindungi backlog koneksi.",
                    "cmd": "sudo sysctl -w net.ipv4.tcp_syncookies=1",
                },
            ],
            "followups": [
                "Pantau CPU dan koneksi aktif (`ss -s`).",
                "Pertimbangkan reverse proxy atau rate-limit di level aplikasi.",
            ],
            "fp": "Uji beban internal atau health-check beruntun dapat menyerupai DoS.",
        }
    if cls == "Reconnaissance":
        return {
            "summary": "Sumber menyentuh banyak port atau layanan dengan flow singkat, konsisten dengan pemindaian jaringan.",
            "impact": [
                "Penyerang memetakan layanan dan versi yang terbuka.",
                "Biasanya tahap awal sebelum eksploitasi.",
            ],
            "iocs": [
                f"Sumber: `{src}`",
                f"Port tersentuh termasuk `{port}`",
                "Banyak koneksi pendek ke port berbeda",
                "Tanpa transfer data bermakna",
            ],
            "steps": [
                _block(a),
                {
                    "title": "Tutup port yang tidak diperlukan",
                    "detail": "Default deny, buka hanya layanan yang dipakai.",
                    "cmd": "sudo ufw default deny incoming\nsudo ufw allow 22/tcp\nsudo ufw enable",
                },
                {
                    "title": "Periksa port yang sedang mendengarkan",
                    "detail": "Pastikan tidak ada layanan tak dikenal.",
                    "cmd": "sudo ss -tulpn",
                },
            ],
            "followups": [
                "Korelasikan dengan alert Exploits dari sumber yang sama.",
                "Tinjau log autentikasi (`/var/log/auth.log`).",
            ],
            "fp": "Scanner kerentanan terjadwal milik tim sendiri akan terlihat identik.",
        }
    if cls == "Exploits":
        return {
            "summary": "Flow cocok dengan pola pengiriman payload eksploit ke layanan yang rentan.",
            "impact": [
                "Potensi eksekusi kode jarak jauh pada host target.",
                "Risiko eskalasi hak akses dan pergerakan lateral.",
            ],
            "iocs": [
                f"Sumber: `{src}`",
                f"Layanan target: `{dst}:{port}`",
                "Payload tidak lazim pada sesi singkat",
                "Proses atau koneksi keluar baru setelah kejadian",
            ],
            "steps": [
                _block(a),
                {
                    "title": "Perbarui paket layanan target",
                    "detail": "Tutup celah yang dieksploitasi.",
                    "cmd": "sudo apt update && sudo apt list --upgradable\nsudo apt upgrade",
                },
                {
                    "title": "Periksa tanda kompromi di host",
                    "detail": "Cari proses dan login mencurigakan.",
                    "cmd": "last -n 20\nsudo ss -tulpn\nps aux --sort=-%cpu | head",
                },
            ],
            "followups": [
                "Isolasi host bila ada indikasi kompromi.",
                "Ambil snapshot VM sebelum remediasi untuk forensik.",
            ],
            "fp": "Aplikasi dengan payload biner besar dapat memicu klasifikasi ini secara keliru.",
        }
    if cls == "Backdoor":
        return {
            "summary": "Flow menunjukkan komunikasi pada pola kanal akses tersembunyi (backdoor).",
            "impact": [
                "Penyerang mungkin memiliki akses persisten.",
                "Data dapat diekstrak lewat kanal tersembunyi.",
            ],
            "iocs": [
                f"Endpoint: `{src}` ↔ `{dst}:{port}`",
                "Port tidak standar atau tinggi",
                "Koneksi berulang berinterval teratur (beaconing)",
                "Layanan atau cron baru yang tak dikenal",
            ],
            "steps": [
                {
                    "title": "Blokir komunikasi pada port backdoor",
                    "detail": "Putus kanal tanpa mematikan host.",
                    "cmd": f"sudo ufw deny in {port}\nsudo ufw deny out {port}",
                },
                _block(a),
                {
                    "title": "Cari proses yang mendengarkan port tersebut",
                    "detail": "Identifikasi biner pelaku.",
                    "cmd": f"sudo ss -tulpn | grep {port}\nsudo systemctl list-units --type=service --state=running",
                },
            ],
            "followups": [
                "Anggap host terkompromi hingga terbukti sebaliknya; pertimbangkan rebuild.",
                "Rotasi semua kredensial yang pernah dipakai di host.",
            ],
            "fp": "Alat administrasi jarak jauh sah di port non-standar dapat tampak serupa.",
        }
    return {
        "summary": "Flow menyimpang dari pola trafik normal dan diklasifikasikan sebagai aktivitas berbahaya.",
        "impact": [
            "Dampak bergantung pada jenis serangan dan layanan target.",
            "Perlu verifikasi manual untuk menentukan cakupan.",
        ],
        "iocs": [
            f"Sumber: `{src}`",
            f"Target: `{dst}:{port}` ({a['protocol']})",
            "Lihat fitur dengan importance tertinggi pada detail alert",
        ],
        "steps": [
            _block(a),
            {
                "title": "Tinjau log layanan target",
                "detail": "Cari anomali sekitar waktu alert.",
                "cmd": 'sudo journalctl --since "-30min" | tail -n 100',
            },
        ],
        "followups": [
            "Korelasikan dengan alert lain dari sumber yang sama.",
            "Beri feedback (true/false positive) agar model dapat dievaluasi.",
        ],
        "fp": "Periksa apakah sumber adalah aset yang dikenal.",
    }
