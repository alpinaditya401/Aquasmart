# Target respons pakan manual maksimal 10 detik

Target ini dihitung sampai **mulai** memberi perintah posisi servo, dari waktu
backend membuat perintah. Durasi buka (1–10 detik) dan laporan selesai adalah
tahap berikutnya. Gerak fisik tetap memerlukan pengamatan atau sensor umpan balik.
Koneksi internet, WiFi, daya, dan perangkat keras tidak memiliki jaminan 100%.

Perubahan:

- Firmware memeriksa satu perintah setiap 1 detik dan mendahulukannya dari telemetri.
- Koneksi HTTPS dipakai ulang agar polling tidak selalu melakukan handshake TLS.
- Handler feeder menjalankan durasi yang diminta dan menutup katup sebelum ACK.
- Firmware menolak perintah setelah `min(expires_at, created_at + 10)`; pemeriksaan
  diulang sesudah penyimpanan jurnal, tepat sebelum memberi perintah posisi servo.
- Jurnal NVS memulihkan perintah yang terputus sebagai gagal, bukan mengulang pakan.
- Backend mengubah feeder yang belum diambil setelah 10 detik menjadi `timeout`.
  Lease pelaksanaan 300 detik tetap tersedia untuk siklus yang sudah dimulai.
- Mode `FEED_FAST_RESPONSE_REQUIRED=true` menolak perintah baru dengan HTTP 503
  jika belum ada paket perangkat nyata, berumur paling lama 30 detik, yang
  menyatakan firmware serta kemampuan polling 1 detik dan jendela mulai 10 detik.
- Web memeriksa riwayat perintah setiap 1 detik dan mencegah klik ulang selama
  perintah yang sama belum terminal.

Keterlambatan sebelum request sampai backend tidak termasuk jendela server.
Waktu sampling paket dan umur paket diperiksa terpisah dari waktu refresh halaman.
ACK berarti firmware melaporkan siklus output, bukan bukti poros servo bergerak.

Validasi mencakup tes backend, kontrak frontend, build Next.js, kompilasi ESP32,
serta tes C++ terhadap kebijakan tenggat dan kode aktuator sebenarnya dengan
driver palsu. Tes aktuator menguji durasi 1, 8, dan 10 detik, penolakan tumpang
tindih/OTA, dan penutupan saat penghitung millis berputar.

Kesiapan release dan keberhasilan tes perangkat harus dicatat terpisah.
Firmware baru perlu benar-benar terpasang dan melaporkan kemampuan di atas
sebelum mode cepat menerima pakan manual. Tanpa koneksi perangkat atau bukti
instalasi firmware, target respons fisik belum dapat dinyatakan lulus.

## Hasil pemasangan dan tes perangkat

- [Rilis v1.4.9](https://github.com/alpinaditya401/Aquasmart/releases/tag/v1.4.9)
  dibangun oleh [workflow 52134309935](https://github.com/alpinaditya401/Aquasmart/actions/runs/52134309935).
  Biner berukuran 1.276.272 byte, di bawah slot 1.310.720 byte. Hash dan ukuran
  diverifikasi di backend; stable 1.4.7 tetap tersedia di cache privat.
- ESP32 melaporkan `updated` pada 23.08.32 WIB dan `valid` pada 23.09.45 WIB.
  Paket aktual sesudah reboot menyatakan `fw_version=1.4.9`,
  `command_poll_interval_ms=1000`, dan `manual_feed_start_window_seconds=10`.
- Backend, web Vercel `aquasmart.my.id`, serta web Instabox sudah diperbarui.
  `FEED_FAST_RESPONSE_REQUIRED=true` aktif pada backend produksi.
- Tes pertama diambil dalam 1 detik tetapi ditolak: serializer model produksi
  lama menghilangkan `simulation`. Respons polling diperbaiki untuk selalu
  mengirim boolean tersebut dan ditambahkan regresi dengan serializer lama.
- Tes ulang melalui API web publik memakai durasi 1 detik dan request ID baru.
  Respons API diterima dalam 0,552 detik; perintah dibuat pukul **23.15.37 WIB**,
  diambil **23.15.38 WIB**, dan ESP32 mengirim ACK `succeeded` **23.15.39 WIB**.
  ID perintah: `c69b819db26429be03ac913e109626ca`.
- Artinya pengambilan perintah terukur 1 detik dan laporan siklus selesai 2 detik
  dari pencatatan backend pada tes ini. Gerak poros dan keluarnya pakan tidak
  diamati langsung. Satu tes berhasil tidak menjamin semua kondisi jaringan/daya.

Bukti JSON lokal: `.local/manual-fast/servo-proof.json` dan
`.local/manual-fast/rollout-result.json`. Tes C++ host (7 bersama suite OTA),
100 tes frontend, build Next.js, dan tes backend produksi (19) berhasil.
Regresi backend/kontrak sesudah perbaikan serializer: 63 tes berhasil.
Pemeriksaan akhir seluruh backend setelah perbaikan: **153 tes berhasil**.

Backup sumber/backend awal mode cepat:
`/data/workspace/aquasmart-data/backups/before-manual-fast-1798387279`.
Backup perbaikan protokol:
`/data/workspace/aquasmart-data/backups/before-manual-protocol-fix-1798388126`.
Backup web:
`/data/workspace/aquasmart-data/backups/before-fast-control-web-1798387518`.
