# Kerangka slide (maksimal 10 slide)

Berkas akhir: PDF bernama `ProjectABS2026-Kelompok[nomor]-LaporFasilitas.pdf`, diunggah ke Google Classroom dan disalin ke `docs/slide.pdf`. Slide terakhir wajib memuat tautan repository (pastikan bisa dibuka): https://github.com/machanly/laporfasilitaskampus

| No | Judul slide | Isi | Penyaji (usulan) |
|---|---|---|---|
| 1 | LaporFasilitas | Nama aplikasi, kelompok, nama, NIM, dan peran anggota | Rehan |
| 2 | Masalah dan tema | Pelaporan kerusakan fasilitas kampus; tiga service dan alasan pembagiannya | Rehan |
| 3 | Arsitektur | Diagram dari README: tiga service, RabbitMQ, Jaeger, database per service | Rehan |
| 4 | Alur utama | Login → buat laporan → B memanggil A → event → C menerima | Marco |
| 5 | Keamanan | JWT, dua peran, secret di `.env`, contoh respons 401/403 berformat Problem Details | Arong |
| 6 | Ketahanan | Timeout, retry, circuit breaker, fallback; tangkapan layar saat Service A mati dan pulih | Marco |
| 7 | Observabilitas | Tangkapan layar trace Jaeger dan log dengan correlation ID yang sama di dua service | Ello |
| 8 | Deployment dan CI | `docker compose up`, health check, tangkapan layar CI hijau | Ello |
| 9 | Evaluasi ISO/IEC 25010 | Ringkasan tabel lima karakteristik beserta buktinya | Rehan |
| 10 | Penutup dan repository | Pelajaran yang didapat, rencana perbaikan, dan tautan repository | Semua |

Semua anggota wajib menyampaikan minimal satu bagian demo (lihat urutan menit 0 sampai 15 di soal). Isi slide dengan bukti dari sistem yang berjalan, bukan ilustrasi.
