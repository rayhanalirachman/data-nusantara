# Batas wilayah

`peta_web.json` dibuat dengan `python3 ambil_geo.py` dari `data/raw/geo/big_kabkota_2026_06.geojson`: 514 kab/kota, kode wilayah BPS. Bentuk provinsi = gabungan kab/kotanya.

- **Sumber:** Badan Informasi Geospasial (BIG), Batas Wilayah Kabupaten/Kota edisi 2026 semester 1 (Juni 2026).
- **Diambil dari:** [dmxsan/indonesia-admin-boundaries](https://github.com/dmxsan/indonesia-admin-boundaries), versi `v2026.06`, berkas `processed-data/simplified/03-districts/indonesia_districts.geojson` (12.720.620 byte), diunduh 22 Desember 2026.
- **Syarat (menurut berkas LICENSE repo itu):** wajib mencantumkan BIG, data mentah tidak boleh dijual ulang tanpa izin BIG, dan "Data batas yang berstatus indikatif tidak dapat dijadikan referensi hukum."
- **Diubah:** garis disederhanakan dan pulau yang sangat kecil tidak digambar.

Batas lama dari dashboard APBD tidak dipakai lagi. Asal dan lisensinya tidak bisa dibuktikan. Repo `denyherianto` yang dulu tercatat sebagai sumbernya hanya berisi 2.084 titik, sedangkan berkas lama 31.103 titik, jadi bukan dari sana.
