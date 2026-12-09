# ADR 0001: Pemilihan message broker

- Status: Diterima
- Konteks: tugas ini mewajibkan `ticket-service` menerbitkan event dan `notification-service` mengonsumsinya lewat broker (RabbitMQ, Kafka, Redis Streams, atau NATS).

## Konteks

Event `ticket.resolved` dikirim satu arah dari satu penerbit ke satu konsumen. Volumenya kecil, tetapi pesan tidak boleh hilang bila konsumen sedang mati. Sistem harus bisa dinyalakan dengan satu perintah `docker compose up` di laptop anggota kelompok.

## Keputusan

Memakai **RabbitMQ** (image `rabbitmq:3.13-management`) dengan satu antrean durable bernama `ticket.resolved`. Pesan dikirim sebagai persistent message lewat exchange bawaan, dan membawa header `correlation_id`. Klien memakai pustaka `pika`.

## Alternatif yang dipertimbangkan

| Alternatif | Alasan tidak dipilih |
|---|---|
| Kafka | Lebih berat (butuh lebih banyak memori dan konfigurasi), dan kelebihannya (replay, throughput besar) tidak dibutuhkan di sini |
| Redis Streams | Bisa, tetapi tidak ada UI bawaan yang mudah dipakai untuk menunjukkan antrean saat demo |
| NATS | Ringan, tetapi tanpa JetStream pesan tidak bertahan saat konsumen mati |

## Konsekuensi

- Pesan bertahan di antrean saat `notification-service` mati, lalu diproses saat ia hidup lagi. UI manajemen ada di http://localhost:15672.
- Penerbitan event dilakukan setelah status tiket tersimpan. Bila broker mati pada saat itu, tiket sudah `resolved` tetapi event tidak terkirim (kegagalan hanya dicatat di log).
- Konsumen belum idempotent dan belum memakai dead-letter queue. Pesan yang gagal diproses dibuang (`nack` tanpa `requeue`), dan pengiriman ulang oleh broker bisa menghasilkan notifikasi ganda. Keduanya butir nilai tambah yang belum dikerjakan.
