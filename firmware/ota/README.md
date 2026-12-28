# Pembaruan AquaSmart ESP32 lewat WiFi

Workflow [Firmware](https://github.com/alpinaditya401/Aquasmart/actions/workflows/firmware.yml) membangun sketch di [aquasmart_esp32](aquasmart_esp32/). Sketch lama di `firmware/esp32` tetap terpisah. Perubahan web dan aplikasi tidak memicu rilis firmware.

Mulai rilis 1.4.9, sketch OTA menangani pakan manual, polling perintah setiap
1 detik, dan tenggat mulai 10 detik. Lihat [kontrak respons manual](../../docs/diagnostics/manual-fast-response-2026-12-27.md).
Waktu tersebut adalah target saat perangkat siap dan koneksi sehat; pengujian
software tidak membuktikan gerak fisik servo. Instruksi di bawah yang menyebut
perintah hanya `ota_check` menjelaskan baseline sebelum 1.4.9.

Kode perangkat dan pengiriman OTA diadaptasi dari [dibe311/aquasmart_iot, commit 602cfb5](https://github.com/dibe311/aquasmart_iot/tree/602cfb5fc81eed713d7108ad87b5149cafe75a5578888e8bbbe0d0c57bccfe0c). Repositori ini membangun biner sendiri dan tidak mengunduh firmware lama.

## Persiapan sebelum rilis pertama

1. Pastikan papan DOIT ESP32 DEVKIT V1 menggunakan layout flash 4 MB dengan dua partisi OTA. Periksa [profil perangkat](aquasmart_esp32/config.example.h) terhadap rangkaian fisik. Pompa GPIO 26 aktif saat boot, servo pakan GPIO 13, DS18B20 GPIO 14. Pakan otomatis diberikan setiap **12 jam** dengan katup terbuka 2 detik. Hitungan pertama dimulai saat ESP32 menyala dan diulang setiap reboot. Pakan manual dari dasbor mengatur ulang interval 12 jam sejak akhir durasi manual. Jadwal pukul 07.00 dan 17.00 WIB tersedia ketika `FEED_USE_INTERVAL=false`. Interval telemetri 10 detik.
2. ESP32 harus sudah menjalankan firmware OTA. Pastikan WiFi dan kunci perangkat tersimpan di NVS `aquasmart` dengan kunci `wifi_nets` atau pasangan `ssid` dan `pass`, serta `key`. Perangkat yang sudah memenuhi syarat bisa menerima pembaruan lewat WiFi. Jika belum, gunakan [provision_nvs](tools/provision_nvs/provision_nvs.ino) via USB sekali, periksa dengan `SHOW`, lalu flash sketch utama tanpa menghapus NVS. Simpan ID perangkat dan alamat API HTTPS yang sesuai. Periksa juga override `ota_url` lama.
3. Ganti kunci perangkat dan sandi WiFi yang pernah tertanam di biner publik. Migrasikan akses baru sebelum mencabut akses lama. Jangan unggah `config.local.h`, kunci, atau sandi. CI menolak konfigurasi lokal dan memeriksa placeholder di `config.example.h`.
4. Jalankan [backend Flask](../../Backend/app/routes/firmware.py) pada host yang diakses ESP32. Bila backend aktif ada di tempat lain, terapkan perubahan endpoint di sana atau arahkan perangkat ke backend yang benar. Pastikan sertifikat TLS dipercaya perangkat.

| Variabel di server | Pengaturan |
| --- | --- |
| `PUBLIC_BASE_URL` | URL HTTPS publik backend tanpa akhiran `/api`, wajib untuk manifest |
| `GITHUB_REPO` | `alpinaditya401/Aquasmart` (default). Periksa override lama di server |
| `PILOT_DEVICES` | Daftar ID perangkat uji dipisah koma, default `AQS-KOLAM-01` |
| `SOAK_DAYS` | Masa uji sebelum versi terbaru dibuka untuk perangkat lain, default 14 hari sejak rilis terbaru |
| `FIRMWARE_DIR` | Direktori penyimpanan persisten untuk cache dan laporan, default `instance/firmware` |
| `FIRMWARE_ADMIN_TOKEN` | Token admin terpisah untuk laporan. Simpan sebagai rahasia di server |

## Mengaktifkan rilis

Profil uji rilis 1.4.8 memakai interval auto feed 10 detik dan durasi buka katup
1,5 detik. Rilis pertama mempertahankan 1.4.7 sebagai stable berdasarkan manifest
backend yang telah diverifikasi. Biner pemulihan 1.4.7 tetap disimpan privat pada
`/data/workspace/aquasmart-data/firmware/1.4.7/firmware.bin` di box Alpin; biner lama
tidak diterbitkan ulang karena berisi konfigurasi lama. Cadangkan direktori
tersebut sebelum memigrasikan server. GitHub menyediakan biner baru mulai 1.4.8;
pemulihan ke 1.4.7 bergantung pada cache persisten backend.

- Buka [Settings → Secrets and variables → Actions → Variables](https://github.com/alpinaditya401/Aquasmart/settings/variables/actions). Setelah konfigurasi perangkat dan server siap, buat repository variable `OTA_NVS_READY` bernilai `true`. Selama variabel belum aktif, CI hanya menguji kode, mengompilasi, dan mengecek manifest.
- Jalankan **Actions → Firmware → Run workflow → main** untuk publikasi pertama. Jika belum ada GitHub Release, versi sumber 1.4.4 menghasilkan **v1.4.5**. Rilis pertama belum punya biner lama untuk pemulihan. Uji satu perangkat dan pastikan laporan `valid` masuk sebelum memperluas penggunaan.
- Selanjutnya cukup push atau merge perubahan sketch ke `main`. CI menaikkan patch dari versi terbesar antara sumber dan rilis terakhir, lalu membuat tag dan [rilis GitHub](https://github.com/alpinaditya401/Aquasmart/releases) berisi `firmware.bin` serta `manifest.json`. Hash direktori sketch mencegah rilis ganda. Versi hanya ditulis pada workspace build.
- Pertahankan rilis OTA sebagai rilis GitHub terbaru. Jika ada rilis lain tanpa manifest valid, penerbitan berhenti untuk mencegah hilangnya informasi pemulihan. Rilis berikutnya mempertahankan `stable` yang lama. Promosi versi teruji dapat dilakukan dengan opsi `--stable` pada [generator manifest](tools/make_manifest.py) dan memperbarui aset manifest terkait.
- Mengubah `OTA_NVS_READY` menjadi `false` menghentikan penerbitan berikutnya. Firmware yang sudah diterbitkan tetap tersedia di server.

## Memeriksa perangkat

Backend mengambil manifest GitHub dengan cache satu jam. ESP32 memeriksa saat boot setelah sinkronisasi waktu dan setiap hari sekitar **03.00–03.30 WIB**. Jika server mendukung antrean `ota_check`, perintah itu dapat meminta pemeriksaan lebih awal. Selama masa uji rilis pertama, perangkat di luar kelompok uji belum ditawari firmware. Rilis berikutnya menggunakan versi stabil selama masa uji.

- `GET /api/firmware/manifest?device_id=ID&fw=VERSI` memerlukan `X-Device-Key`. Pastikan versi dan URL HTTPS sesuai.
- `GET /api/firmware/bin/VERSI?device_id=ID` menggunakan kunci yang sama. Backend memeriksa izin perangkat dan SHA-256.
- `POST /api/firmware/report` mencatat hasil proses dari ESP32. Lihat `GET /api/firmware/status` memakai `X-Admin-Token` untuk memeriksa `fw_version` dan kejadian `valid` setelah reboot. Build hijau hanya memastikan firmware berhasil dibuat.

## Pengujian

Dari direktori `firmware/ota`, jalankan `python -m unittest discover -s tools -p test_ota.py -v`. Dari `Backend`, jalankan `python -m pytest tests/test_firmware.py tests/test_kontrak.py`. GitHub Actions memeriksa hasil kompilasi dengan ESP32 core 4.0.0 dan batas slot 1.310.720 byte.
