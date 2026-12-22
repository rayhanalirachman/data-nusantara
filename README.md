# Data Nusantara

Portal data ekonomi dan SDGs Indonesia, dalam ringkasan, peta, grafik, dan tabel yang bisa diunduh sebagai CSV.

**Situs: https://rayhanalirachman.github.io/data-nusantara/**

Isinya 113 indikator: 109 dalam 16 tujuan SDGs, ditambah data dasar ekonomi dan penduduk. Semuanya ada di tingkat nasional atau provinsi, dan 45 di antaranya sampai kabupaten/kota. Situs ini dibuat perorangan, bukan situs resmi BPS atau pemerintah. Seri yang beda metode atau sumber tidak disambung, tetapi jadi pilihan data sendiri.

## Cara kerjanya

1. `ambil_*.py` dan `olah_pdf_*.py` mengumpulkan data dari sumbernya (BPS perlu kunci WebAPI sendiri di `BPS_API_KEY_FILE`).
2. `bersihkan.py`, lalu `bangun_duckdb.py`, menyatukannya jadi satu database DuckDB.
3. `ekspor_web.py` memecahnya jadi berkas JSON kecil di `situs/data/`.
4. `situs/` ditulis dengan Rust (Leptos) dan jalan di browser sebagai WebAssembly, tanpa server.

Data mentah dan database tidak ikut di repo ini. Untuk menjalankan situsnya cukup langkah berikut (perlu [Trunk](https://trunkrs.dev) dan target `wasm32-unknown-unknown`):

```bash
cd situs && trunk serve --release
```

Cabang `gh-pages` berisi hasil build yang diterbitkan.

## Sumber data

- **Badan Pusat Statistik (BPS).** Layanan ini menggunakan API Badan Pusat Statistik (BPS). Angka bertanda "dihitung" adalah olahan situs ini, bukan produk resmi BPS.
- **Kementerian Kesehatan** (Riskesdas, SSGI, SKI), **Kementerian Lingkungan Hidup** (IKLH, IKPS, emisi, SIPSN), dan **Kementerian ESDM**.
- **Hansen/UMD/Google/USGS/NASA** lewat Global Forest Watch, CC BY 4.0.
- **Batas wilayah:** © Badan Informasi Geospasial (BIG), disederhanakan. Tidak dapat dijadikan acuan hukum. Rinciannya di [data/geo/README.md](data/geo/README.md).

Hak atas data tetap pada pemiliknya. Kalau memakai data dari sini, cantumkan sumber aslinya dan ikuti ketentuannya.
