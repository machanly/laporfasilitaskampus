# Changelog

Format mengikuti [Keep a Changelog](https://keepachangelog.com/id-ID/1.1.0/) dan versi mengikuti [Semantic Versioning](https://semver.org/lang/id/).

## [Unreleased]

## [1.0.0] - YYYY-MM-DD

Rilis pertama (isi tanggal rilis saat membuat tag `v1.0.0`).

### Added
- Tiga service: `facility-service`, `ticket-service`, dan `notification-service`, masing-masing dengan basis data SQLite sendiri.
- Alur REST `ticket-service` → `facility-service` dan alur event `ticket.resolved` lewat RabbitMQ ke `notification-service`.
- Login JWT, dua peran (`user` dan `admin`), dan otorisasi per peran; secret dan password akun uji dibaca dari `.env`.
- Format error seragam Problem Details (RFC 9457) dan katalog error.
- Timeout, retry, circuit breaker, fallback, dan verifikasi ulang otomatis untuk panggilan ke `facility-service`; status breaker tampil di `GET /health`.
- Log JSON dengan correlation ID lintas service dan tracing OpenTelemetry ke Jaeger.
- Deployment dengan satu perintah `docker compose up`, health check per service.
- CI GitHub Actions: lint, test otomatis, dan build image.
- Dokumentasi: README, quickstart, OpenAPI, AsyncAPI, katalog error, ADR, dan evaluasi ISO/IEC 25010.

[Unreleased]: https://github.com/machanly/laporfasilitaskampus/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/machanly/laporfasilitaskampus/releases/tag/v1.0.0
