# Quickstart

Prasyarat: Docker dan Docker Compose.

1. Clone repository dan masuk ke foldernya.
2. Salin konfigurasi: `cp .env.example .env` (Windows PowerShell: `Copy-Item .env.example .env`), lalu ganti password.
3. Nyalakan sistem: `docker compose up --build`
4. Tunggu semua service berstatus healthy (`docker compose ps`).
5. Coba alur utama (lihat bagian di bawah).

## Mencoba alur (sebelum Tahap 3, belum memakai token)

```bash
curl http://localhost:8002/facilities
curl -X POST http://localhost:8001/tickets -H "Content-Type: application/json" \
  -d '{"facility_id":1,"description":"Proyektor mati total"}'
curl -X PATCH http://localhost:8001/tickets/1/status -H "Content-Type: application/json" \
  -d '{"status":"resolved"}'
curl http://localhost:8003/notifications
```

Hasil akhir: `notifications` berisi satu notifikasi untuk tiket 1 (dihasilkan lewat event `ticket.resolved`).
