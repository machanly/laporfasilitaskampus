# LaporFasilitas

Aplikasi pelaporan kerusakan fasilitas kampus (tugas akhir TIK3181).

## Anggota
| Nama | NIM | Peran |
|---|---|---|
| (isi) | (isi) | Koordinator, arsitek, dan dokumentasi |
| (isi) | (isi) | Backend dan integrasi |
| (isi) | (isi) | Keamanan |
| (isi) | (isi) | DevOps, observabilitas, dan QA |

## Service
- `facility-service` (A): data fasilitas, REST
- `ticket-service` (B): laporan kerusakan, memanggil A, menerbitkan event
- `notification-service` (C): konsumen event `ticket.resolved`

(Diagram, cara menjalankan, dan akun uji diisi seiring pengerjaan.)

## Cara menjalankan
Lihat [docs/quickstart.md](docs/quickstart.md).

## Akun uji
| Username | Peran | Password |
|---|---|---|
| `mahasiswa` | user | `SEED_USER_PASSWORD` di `.env` |
| `admin` | admin | `SEED_ADMIN_PASSWORD` di `.env` |

## Dokumentasi
- [Quickstart](docs/quickstart.md)
- [Katalog error](docs/errors.md)
- [OpenAPI](docs/api/openapi.yaml) dan [AsyncAPI](docs/api/asyncapi.yaml)
