# Status antrean pakan yang kedaluwarsa

Pada 27 Desember 2026, perintah pakan 8 detik dibuat pukul 19.53.28 WIB dengan
`expires_at` pukul 19.58.28 WIB. ESP32 kembali polling pukul 19.59.05 WIB.
Firmware tidak mendapatkan perintah lama karena sudah kedaluwarsa, tetapi status
antrean tetap `pending` sampai pembersihan berdasarkan umur 10 menit berjalan.

Perbaikan menggunakan `expires_at <= now` untuk mengubah perintah `pending`
menjadi `timeout` dan mengisi waktu penutupan status `completed_at`. Riwayat
perintah, riwayat pakan, polling perangkat, dan pengiriman perintah baru melakukan
pembersihan sesuai perangkat setelah autentikasi. Scheduler dan CLI memakai
aturan yang sama, sehingga halaman tidak bergantung pada scheduler aktif.

Perintah yang sudah `delivered` tetap mengikuti alur ACK. Perintah kedaluwarsa
tidak dikirim ulang; retry dengan request ID lama mengembalikan status terminal.
Pengujian perintah pakan dilakukan hanya pada database pengujian.

Validasi: 148 tes backend repo lolos, 14 tes pada salinan backend produksi lolos.
Sumber produksi yang memiliki penyesuaian sendiri dipertahankan. Backup sumber
dan database sebelum pemasangan ada di
`/data/workspace/aquasmart-data/backups/before-command-expiry-1798376833`.

Verifikasi setelah restart backend: endpoint backend dan BFF publik
`aquasmart.my.id` menampilkan perintah asli sebagai `timeout`, tanpa
`delivered_at`. Halaman kontrol publik menampilkan label “Tanpa balasan”.
Tidak ada perintah pakan baru dikirim ke alat selama pemasangan.

Perubahan ini memperbaiki status kedaluwarsa; interval polling firmware dan
koneksi WiFi tidak diubah.
