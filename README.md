# LaporFasilitas

Aplikasi pelaporan kerusakan fasilitas kampus berbasis tiga service kecil yang saling memanggil lewat REST dan saling memberi kabar lewat event. Dibuat sebagai Tugas Akhir Kelompok TIK3181 (Aplikasi Berorientasi Service).

## Anggota dan peran

| Nama | NIM | Peran |
|---|---|---|
| Rehan | (isi) | Koordinator, arsitek, dan dokumentasi |
| Marco | (isi) | Backend dan integrasi |
| Arong | (isi) | Keamanan |
| Ello | (isi) | DevOps, observabilitas, dan QA |

## Gambaran sistem

```mermaid
flowchart LR
    U["Pengguna / Admin"] -->|"REST + JWT"| B["ticket-service (Service B) :8001"]
    B -->|"REST: periksa fasilitas (timeout, retry, circuit breaker)"| A["facility-service (Service A) :8002"]
    B -->|"event ticket.resolved"| MQ[("RabbitMQ")]
    MQ --> C["notification-service (Service C) :8003"]
    B --- DB1[("SQLite: tiket dan akun")]
    A --- DB2[("SQLite: fasilitas")]
    C --- DB3[("SQLite: notifikasi")]
    B -.->|"trace"| J["Jaeger :16686"]
    A -.->|"trace"| J
    C -.->|"trace"| J
```

Alur utama: pengguna login dan membuat laporan di `ticket-service`; `ticket-service` memeriksa fasilitas ke `facility-service`; saat admin menyelesaikan laporan, `ticket-service` menerbitkan event `ticket.resolved` dan `notification-service` mencatat notifikasi untuk pelapor.
Bila `facility-service` mati, laporan tetap diterima (fallback) dan diverifikasi ulang setelah service pulih.

## Cara menjalankan

Prasyarat: Docker dan Docker Compose.

1. Clone repository ini dan masuk ke foldernya.
2. Salin konfigurasi: `cp .env.example .env` (PowerShell: `Copy-Item .env.example .env`), lalu ganti nilainya.
3. Nyalakan sistem: `docker compose up --build`
4. Tunggu semua service berstatus healthy: `docker compose ps`
5. Ikuti contoh alur di [docs/quickstart.md](docs/quickstart.md); Jaeger ada di http://localhost:16686.

## Akun uji

| Username | Peran | Password |
|---|---|---|
| `mahasiswa` | user | nilai `SEED_USER_PASSWORD` di `.env` |
| `admin` | admin | nilai `SEED_ADMIN_PASSWORD` di `.env` |

## Dokumentasi

- [Quickstart](docs/quickstart.md)
- [Kontrak REST (OpenAPI)](docs/api/openapi.yaml) dan [kontrak event (AsyncAPI)](docs/api/asyncapi.yaml)
- [Katalog error](docs/errors.md)
- [Observabilitas](docs/observabilitas.md) dan [bukti](docs/bukti/)
- [Catatan keputusan arsitektur (ADR)](docs/adr/)
- [Evaluasi ISO/IEC 25010](docs/evaluasi.md)
- [Penggunaan AI](docs/penggunaan-ai.md)
- [CHANGELOG](CHANGELOG.md)

## Struktur repository

```
services/facility-service/      Service A (REST, data fasilitas)
services/ticket-service/        Service B (REST, login, tiket, penerbit event)
services/notification-service/  Service C (konsumen event)
compose.yaml, .env.example      Deployment
.github/workflows/ci.yml        CI (lint, test, build image)
docs/                           Dokumentasi
```
