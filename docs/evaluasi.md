# Evaluasi ISO/IEC 25010

Tabel ini menilai LaporFasilitas pada lima karakteristik kualitas. Kolom **Bukti** harus berisi hasil pengukuran dari sistem yang benar-benar berjalan (isi bagian bertanda *(isi)* setelah diuji lewat `docker compose up`).

| Karakteristik | Pertanyaan yang diukur | Cara mengukur | Bukti | Penilaian | Rencana perbaikan |
|---|---|---|---|---|---|
| **Kesesuaian fungsional** | Apakah alur login → buat laporan → selesaikan → notifikasi berjalan sesuai kontrak? | Jalankan alur di `docs/quickstart.md`; bandingkan dengan `openapi.yaml` dan `asyncapi.yaml` | Test otomatis di tiap service (CI hijau, *(isi: jumlah test)*); tangkapan layar hasil `GET /notifications` *(isi)* | *(isi)* | Tambah pagination dan filter pada `GET /tickets` |
| **Keandalan** | Apakah laporan tetap diterima saat `facility-service` mati, dan sistem pulih sendiri? | `docker compose stop facility-service`, buat tiket, `docker compose start facility-service`, tunggu verifikasi ulang | Waktu respons saat A mati *(isi: ms)*; status breaker `open` lalu `closed` *(isi: tangkapan layar `/health`)*; tiket berubah `facility_verified: true` *(isi)* | *(isi)* | Tambah idempotent consumer dan dead-letter queue untuk event |
| **Keamanan** | Apakah akses tanpa token atau dengan peran salah ditolak, dan apakah secret terjaga? | Coba `POST /tickets` tanpa token (401), `PATCH` status sebagai `mahasiswa` (403); periksa repo tidak memuat secret | Test akses ditolak di `ticket-service` *(isi: nama test)*; hasil pencarian secret di repo *(isi)* | *(isi)* | Rate limiting login, refresh token, tutup port `facility-service` dari luar |
| **Kemudahan pemeliharaan** | Apakah kode mudah diubah dan diperiksa otomatis? | Lint dan test di CI pada setiap push; modul terpisah per service | Tangkapan layar CI hijau *(isi)*; hasil `ruff check` *(isi)* | *(isi)* | Tambah test integrasi dengan RabbitMQ sungguhan di CI |
| **Portabilitas** | Apakah orang lain bisa menjalankan sistem hanya dari README? | Anggota yang tidak menulis quickstart menjalankannya di laptopnya sendiri dari repo yang baru di-clone | Laporan uji quickstart: nama penguji, langkah yang gagal, waktu sampai semua service healthy *(isi)* | *(isi)* | Publikasikan image ke registry |

## Cara mengisi kolom Penilaian

Gunakan skala sederhana, misalnya *Baik*, *Cukup*, atau *Kurang*, dan tulis alasannya satu kalimat berdasarkan bukti di kolom sebelumnya. Penilaian tanpa bukti dihitung sebagai "Cukup" di rubrik.

## Catatan batas evaluasi

Uji beban (k6) belum dilakukan sehingga karakteristik *Efisiensi kinerja* tidak dinilai.
