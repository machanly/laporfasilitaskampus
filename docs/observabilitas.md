# Observabilitas

## Log terstruktur (JSON)

Setiap service mencetak log JSON ke stdout. Contoh satu baris:

```json
{"timestamp": "2026-12-08T14:34:34+00:00", "level": "INFO", "service": "facility-service",
 "logger": "access", "message": "request selesai", "correlation_id": "demo-corr-001",
 "trace_id": "3d74eadee5edacfa5d4e9b4bfa52e614", "method": "GET", "path": "/facilities/1",
 "status": 200, "duration_ms": 1.2}
```

## Correlation ID

- Klien boleh mengirim header `X-Correlation-ID`; bila tidak ada, service membuatnya sendiri.
- `ticket-service` meneruskan header yang sama saat memanggil `facility-service`, dan menaruhnya di header pesan
  event `ticket.resolved`, sehingga `notification-service` mencatatnya juga.
- Setiap respons membawa header `X-Correlation-ID` dan error Problem Details memuat `correlation_id`.

Cara menunjukkannya (PowerShell, setelah `docker compose up`; ganti `$USER_TOKEN`):

```powershell
curl.exe -X POST http://localhost:8001/tickets -H "Authorization: Bearer $USER_TOKEN" `
  -H "X-Correlation-ID: demo-001" -H "Content-Type: application/json" `
  -d '{\"facility_id\":1,\"description\":\"Proyektor mati total\"}'
docker compose logs ticket-service facility-service | Select-String "demo-001"
```

Baris dari `ticket-service` dan `facility-service` akan memuat `correlation_id` yang sama.

## Tracing (Jaeger)

Service mengirim trace ke Jaeger lewat OpenTelemetry (OTLP/HTTP). Buka **http://localhost:16686**,
pilih service `ticket-service`, klik **Find Traces**, lalu buka trace `POST /tickets`.
Di dalamnya terlihat rentang waktu `ticket-service` (SERVER), panggilan keluar `GET` (CLIENT),
dan `facility-service` (SERVER) dalam satu trace yang sama. Endpoint `/health` sengaja tidak dilacak.

Tracing hanya aktif bila variabel `OTEL_EXPORTER_OTLP_ENDPOINT` diatur (sudah di `compose.yaml`).
Untuk mencoba tanpa Jaeger, set `OTEL_TRACES_EXPORTER=console`.

## Bukti untuk penilaian

Simpan di `docs/bukti/`: tangkapan layar trace di Jaeger dan cuplikan log ber-correlation ID.
Lihat [bukti/README.md](bukti/README.md).
