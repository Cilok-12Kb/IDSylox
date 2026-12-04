import type { Alert } from '../types'

export interface Step {
  title: string
  detail: string
  cmd?: string
}

export interface ClassTemplate {
  summary: string
  impact: string[]
  iocs: (a: Alert) => string[]
  steps: (a: Alert) => Step[]
  followups: string[]
  fpNote: string
}

const blockIp = (a: Alert): Step => ({
  title: `Blokir sementara ${a.srcIp}`,
  detail: 'Tolak lalu lintas masuk dari sumber (perlu persetujuan analis).',
  cmd: `sudo ufw deny from ${a.srcIp} to any\n# atau dengan iptables:\nsudo iptables -I INPUT -s ${a.srcIp} -j DROP`,
})

export const TEMPLATES: Record<'DoS' | 'Reconnaissance' | 'Exploits' | 'Backdoor' | 'generic', ClassTemplate> = {
  DoS: {
    summary: 'Pola flow berpaket sangat sedikit dan berdurasi pendek dalam volume tinggi, khas serangan penolakan layanan.',
    impact: ['Layanan pada port target melambat atau tidak merespons.', 'Antrean koneksi (SYN backlog) dan CPU server dapat habis.'],
    iocs: (a) => [`Sumber: \`${a.srcIp}\``, `Target: \`${a.dstIp}:${a.dstPort}\` (${a.protocol})`, 'Lonjakan flow per detik dari satu sumber', 'Rasio paket keluar ≈ 0 (tanpa balasan)'],
    steps: (a) => [
      blockIp(a),
      { title: 'Batasi laju koneksi baru ke port target', detail: 'Rate-limit untuk meredam banjir koneksi.', cmd: `sudo ufw limit ${a.dstPort}/${a.protocol.toLowerCase()}\nsudo iptables -A INPUT -p ${a.protocol.toLowerCase()} --dport ${a.dstPort} -m hashlimit --hashlimit-above 50/sec --hashlimit-mode srcip --hashlimit-name dos -j DROP` },
      { title: 'Aktifkan SYN cookies', detail: 'Melindungi backlog koneksi.', cmd: 'sudo sysctl -w net.ipv4.tcp_syncookies=1' },
    ],
    followups: ['Pantau CPU dan koneksi aktif (`ss -s`).', 'Pertimbangkan reverse proxy atau rate-limit di level aplikasi.'],
    fpNote: 'Uji beban internal atau health-check beruntun dapat menyerupai DoS.',
  },
  Reconnaissance: {
    summary: 'Sumber menyentuh banyak port atau layanan dengan flow singkat, konsisten dengan pemindaian jaringan.',
    impact: ['Penyerang memetakan layanan dan versi yang terbuka.', 'Biasanya tahap awal sebelum eksploitasi.'],
    iocs: (a) => [`Sumber: \`${a.srcIp}\``, `Port tersentuh termasuk \`${a.dstPort}\``, 'Banyak koneksi pendek ke port berbeda', 'Tanpa transfer data bermakna'],
    steps: (a) => [
      blockIp(a),
      { title: 'Tutup port yang tidak diperlukan', detail: 'Default deny, buka hanya layanan yang dipakai.', cmd: 'sudo ufw default deny incoming\nsudo ufw allow 22/tcp\nsudo ufw enable' },
      { title: 'Periksa port yang sedang mendengarkan', detail: 'Pastikan tidak ada layanan tak dikenal.', cmd: 'sudo ss -tulpn' },
    ],
    followups: ['Korelasikan dengan alert Exploits dari sumber yang sama.', 'Tinjau log autentikasi (`/var/log/auth.log`).'],
    fpNote: 'Scanner kerentanan terjadwal milik tim sendiri akan terlihat identik.',
  },
  Exploits: {
    summary: 'Flow cocok dengan pola pengiriman payload eksploit ke layanan yang rentan.',
    impact: ['Potensi eksekusi kode jarak jauh pada host target.', 'Risiko eskalasi hak akses dan pergerakan lateral.'],
    iocs: (a) => [`Sumber: \`${a.srcIp}\``, `Layanan target: \`${a.dstIp}:${a.dstPort}\``, 'Payload tidak lazim pada sesi singkat', 'Proses atau koneksi keluar baru setelah kejadian'],
    steps: (a) => [
      blockIp(a),
      { title: 'Perbarui paket layanan target', detail: 'Tutup celah yang dieksploitasi.', cmd: 'sudo apt update && sudo apt list --upgradable\nsudo apt upgrade' },
      { title: 'Periksa tanda kompromi di host', detail: 'Cari proses dan login mencurigakan.', cmd: 'last -n 20\nsudo ss -tulpn\nps aux --sort=-%cpu | head' },
    ],
    followups: ['Isolasi host bila ada indikasi kompromi.', 'Ambil snapshot VM sebelum remediasi untuk forensik.'],
    fpNote: 'Aplikasi dengan payload biner besar dapat memicu klasifikasi ini secara keliru.',
  },
  Backdoor: {
    summary: 'Flow menunjukkan komunikasi pada pola kanal akses tersembunyi (backdoor).',
    impact: ['Penyerang mungkin memiliki akses persisten.', 'Data dapat diekstrak lewat kanal tersembunyi.'],
    iocs: (a) => [`Endpoint: \`${a.srcIp}\` ↔ \`${a.dstIp}:${a.dstPort}\``, 'Port tidak standar atau tinggi', 'Koneksi berulang berinterval teratur (beaconing)', 'Layanan atau cron baru yang tak dikenal'],
    steps: (a) => [
      { title: 'Blokir komunikasi pada port backdoor', detail: 'Putus kanal tanpa mematikan host.', cmd: `sudo ufw deny in ${a.dstPort}\nsudo ufw deny out ${a.dstPort}` },
      blockIp(a),
      { title: 'Cari proses yang mendengarkan port tersebut', detail: 'Identifikasi biner pelaku.', cmd: `sudo ss -tulpn | grep ${a.dstPort}\nsudo systemctl list-units --type=service --state=running` },
    ],
    followups: ['Anggap host terkompromi hingga terbukti sebaliknya; pertimbangkan rebuild.', 'Rotasi semua kredensial yang pernah dipakai di host.'],
    fpNote: 'Alat administrasi jarak jauh sah di port non-standar dapat tampak serupa.',
  },
  generic: {
    summary: 'Flow menyimpang dari pola trafik normal dan diklasifikasikan sebagai aktivitas berbahaya.',
    impact: ['Dampak bergantung pada jenis serangan dan layanan target.', 'Perlu verifikasi manual untuk menentukan cakupan.'],
    iocs: (a) => [`Sumber: \`${a.srcIp}\``, `Target: \`${a.dstIp}:${a.dstPort}\` (${a.protocol})`, 'Lihat fitur dengan importance tertinggi pada detail alert'],
    steps: (a) => [
      blockIp(a),
      { title: 'Tinjau log layanan target', detail: 'Cari anomali sekitar waktu alert.', cmd: 'sudo journalctl --since "-30min" | tail -n 100' },
    ],
    followups: ['Korelasikan dengan alert lain dari sumber yang sama.', 'Beri feedback (true/false positive) agar model dapat dievaluasi.'],
    fpNote: 'Periksa apakah sumber adalah aset yang dikenal.',
  },
}
