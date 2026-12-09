# ADR 0002: Strategi autentikasi dan otorisasi

- Status: Diterima

## Konteks

Endpoint yang mengubah data harus bertoken, sistem harus punya minimal dua peran, dan secret tidak boleh ditulis di kode.

## Keputusan

- **Token JWT** (algoritma HS256, pustaka `PyJWT`) diterbitkan oleh `ticket-service` lewat `POST /auth/login`. Isi token: `sub` (username), `role`, `iat`, dan `exp` (bawaan 60 menit).
- **Dua peran:** `user` (membuat laporan, melihat laporan miliknya) dan `admin` (melihat semua laporan dan mengubah status).
- **Akun uji** (`mahasiswa` dan `admin`) dibuat saat service menyala dari variabel lingkungan `SEED_USER_PASSWORD` dan `SEED_ADMIN_PASSWORD`. Password disimpan sebagai hash PBKDF2-SHA256 dengan salt.
- **Secret** (`JWT_SECRET`, password akun uji, kredensial RabbitMQ) dibaca dari berkas `.env` yang tidak masuk Git. Repository hanya memuat `.env.example`, dan Compose berhenti dengan pesan jelas bila nilainya kosong.
- **Pemeriksaan di service yang menerbitkan token.** Hanya `ticket-service` yang memverifikasi token.

## Alternatif yang dipertimbangkan

| Alternatif | Alasan tidak dipilih |
|---|---|
| Sesi/cookie | Tidak cocok untuk API antar-klien dan sulit diuji dengan curl |
| OAuth2/OpenID (misalnya Keycloak) | Terlalu besar untuk lingkup tugas; menambah satu service lagi |
| API key statis | Tidak membawa identitas dan peran per pengguna |
| JWT asimetris (RS256) | Berguna bila banyak service memverifikasi token; di sini hanya satu service yang memverifikasi |

## Konsekuensi

- Sederhana dan mudah didemokan: tanpa token dibalas 401, peran salah dibalas 403, keduanya berformat Problem Details.
- `facility-service` dan `notification-service` tidak meminta token karena hanya dipanggil antar-service dan tidak mengubah data lewat pengguna. Port `facility-service` (8002) dibuka ke host untuk kemudahan demo; di produksi port itu harus ditutup atau dilindungi gateway.
- Belum ada refresh token, pencabutan token, atau pembatasan percobaan login (rate limiting).
- Dengan HS256, siapa pun yang memegang `JWT_SECRET` bisa membuat token valid, jadi nilainya harus acak, panjang, dan dirahasiakan.
