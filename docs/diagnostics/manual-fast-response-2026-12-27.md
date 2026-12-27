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
