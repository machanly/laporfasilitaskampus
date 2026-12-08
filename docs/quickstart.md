# Quickstart

Prasyarat: Docker dan Docker Compose.

1. Clone repository dan masuk ke foldernya.
2. Salin konfigurasi: `cp .env.example .env` (Windows PowerShell: `Copy-Item .env.example .env`), lalu ganti nilainya (terutama `JWT_SECRET` dan password).
3. Nyalakan sistem: `docker compose up --build`
4. Tunggu semua service berstatus healthy (`docker compose ps`).
5. Coba alur utama di bawah.

## Akun uji

| Username | Peran | Password |
|---|---|---|
| `mahasiswa` | user | nilai `SEED_USER_PASSWORD` di `.env` |
| `admin` | admin | nilai `SEED_ADMIN_PASSWORD` di `.env` |

## Mencoba alur

Contoh memakai bash/curl (di PowerShell, gunakan `curl.exe` atau Postman). Ganti password sesuai `.env`.

```bash
# 1. Login sebagai mahasiswa dan admin
curl -X POST http://localhost:8001/auth/login -H "Content-Type: application/json" \
  -d '{"username":"mahasiswa","password":"user-pass-dev"}'
curl -X POST http://localhost:8001/auth/login -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin-pass-dev"}'
# salin access_token masing-masing ke USER_TOKEN dan ADMIN_TOKEN

# 2. Lihat fasilitas (facility-service, Service A)
curl http://localhost:8002/facilities

# 3. Mahasiswa membuat laporan (B memanggil A untuk memeriksa fasilitas)
curl -X POST http://localhost:8001/tickets -H "Authorization: Bearer $USER_TOKEN" \
  -H "Content-Type: application/json" -d '{"facility_id":1,"description":"Proyektor mati total"}'

# 4. Mahasiswa mencoba mengubah status -> ditolak 403 (ERR-AUTH-003)
curl -X PATCH http://localhost:8001/tickets/1/status -H "Authorization: Bearer $USER_TOKEN" \
  -H "Content-Type: application/json" -d '{"status":"resolved"}'

# 5. Admin menyelesaikan tiket -> event ticket.resolved diterbitkan
curl -X PATCH http://localhost:8001/tickets/1/status -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" -d '{"status":"resolved"}'

# 6. Cek notifikasi yang dihasilkan consumer (notification-service, Service C)
curl http://localhost:8003/notifications
```

Tanpa token, `POST /tickets` dibalas 401 (`ERR-AUTH-001`). Daftar kode error ada di [errors.md](errors.md).

## Demo ketahanan (Service A dimatikan)

```bash
# 1. Matikan facility-service
docker compose stop facility-service

# 2. Buat tiket lagi (langkah 3 di atas): tetap berhasil (201), tetapi "facility_verified": false
#    Permintaan pertama sedikit lebih lambat (retry); berikutnya cepat karena circuit breaker terbuka.

# 3. Lihat status breaker
curl http://localhost:8001/health      # "facility_circuit_breaker": "open"

# 4. Nyalakan kembali
docker compose start facility-service

# 5. Tunggu sekitar 15 detik, lalu buat tiket lagi: "facility_verified": true,
#    breaker kembali "closed", dan tiket lama berubah menjadi terverifikasi.
curl http://localhost:8001/tickets -H "Authorization: Bearer $ADMIN_TOKEN"
```

Catatan: panduan melihat log, correlation ID, dan trace ada di [observabilitas.md](observabilitas.md).
