# Katalog Error

Semua error memakai format **Problem Details (RFC 9457)** dengan `Content-Type: application/problem+json`.

Contoh:

```json
{
  "type": "https://laporfasilitas.local/errors/ERR-FAC-001",
  "title": "Fasilitas tidak ditemukan",
  "status": 404,
  "code": "ERR-FAC-001",
  "instance": "/tickets",
  "detail": "Fasilitas dengan id 99 tidak ada.",
  "correlation_id": "1d563a28-8b3c-4433-b153-c008cacf55e9"
}
```

Field `errors` (daftar `field` dan `message`) hanya muncul pada error validasi (`ERR-VAL-001`).
Header `X-Correlation-ID` dikirim di setiap respons dan nilainya sama dengan field `correlation_id`.

| Kode | HTTP | Service | Arti | Penanganan |
|---|---|---|---|---|
| ERR-AUTH-001 | 401 | ticket | Token tidak ada, rusak, atau kedaluwarsa | Login ulang lewat `POST /auth/login`, kirim `Authorization: Bearer <token>` |
| ERR-AUTH-002 | 401 | ticket | Username atau password salah | Periksa kredensial |
| ERR-AUTH-003 | 403 | ticket | Peran tidak diizinkan, atau tiket milik pengguna lain | Gunakan akun dengan peran yang sesuai |
| ERR-FAC-001 | 404 | facility, ticket | Fasilitas tidak ditemukan | Periksa `facility_id` lewat `GET /facilities` |
| ERR-TKT-001 | 404 | ticket | Tiket tidak ditemukan | Periksa id tiket |
| ERR-VAL-001 | 422 | semua | Data permintaan tidak valid | Perbaiki field yang disebut pada `errors` |
| ERR-HTTP-nnn | nnn | semua | Error HTTP umum dari framework, misalnya rute tidak ada (404) atau metode salah (405) | Periksa URL dan metode |
| ERR-GEN-500 | 500 | semua | Kesalahan internal server | Laporkan ke tim; lihat log dengan `correlation_id` |

## Catatan: facility-service tidak tersedia

Bila `facility-service` mati, `POST /tickets` **tidak** menghasilkan error. Tiket tetap dibuat (201) dengan
`facility_verified: false` (fallback). Setelah `facility-service` pulih, tiket tersebut diverifikasi ulang
otomatis dan `facility_verified` berubah menjadi `true`. Kode `ERR-FAC-001` (404) tetap dikembalikan bila
`facility-service` hidup dan memastikan fasilitas tidak ada.
