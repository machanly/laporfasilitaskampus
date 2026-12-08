# Bukti

Isi folder ini dengan berkas hasil sistem yang benar-benar berjalan (jangan diambil dari tempat lain):

| Berkas | Isi | Cara mendapatkannya |
|---|---|---|
| `trace-jaeger.png` | Satu trace `POST /tickets` yang memuat ticket-service dan facility-service | Jaeger UI di http://localhost:16686 |
| `log-correlation-id.txt` | Cuplikan log JSON dari dua service dengan `correlation_id` yang sama | `docker compose logs ticket-service facility-service` |
| `demo-cadangan.mp4` | Video demo maksimal 5 menit | Rekam layar saat menjalankan alur lengkap |
| `ci-hijau.png` | Tangkapan layar workflow CI berstatus hijau di tab Actions GitHub | GitHub, tab Actions |
