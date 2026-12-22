#!/usr/bin/env python3
"""Ambil data resmi BPS (WebAPI) ke CSV tidy. Hanya pustaka standar Python.

Pakai:
  BPS_API_KEY=...            python3 ambil_bps.py ambil [kode ...]   # semua dataset, atau yang disebut
  BPS_API_KEY_FILE=/path/key python3 ambil_bps.py ambil
  python3 ambil_bps.py cek                                           # pemeriksaan (assert) + ringkasan angka
Respons mentah disimpan di data/raw/ (cache); jalankan ulang akan melanjutkan dari cache.
Kunci API tidak pernah ditulis ke berkas mana pun.
"""
import csv, glob, html, json, os, random, re, sys, time, urllib.error, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data"); RAW = os.path.join(DATA, "raw")
BASE = "https://webapi.bps.go.id/v1/api/"
UA = "Mozilla/5.0"
COLS = ["kode_wilayah", "wilayah", "tingkat", "rincian", "tahun", "periode", "nilai", "seri", "var_id"]
KATCOLS = ["kode", "nama", "var_id", "judul_bps", "satuan", "tingkat", "tahun_awal", "tahun_akhir", "jumlah_angka",
           "seri", "catatan", "url_tanpa_key", "diambil"]


def _key():
    k = os.environ.get("BPS_API_KEY", "").strip()
    f = os.environ.get("BPS_API_KEY_FILE")
    if not k and f:
        k = open(f).read().strip()
    return k


# ---------------------------------------------------------------- seri IHK (basis berganti di tengah tabel var 2 / var 1)
def seri_ihk(th, per):
    """Tabel IHK/inflasi BPS var 1 dan 2 memuat banyak tahun dasar. Batas diambil dari catatan BPS
    dan dicek terhadap lonjakan indeks nasional (lihat cek)."""
    m = {"Januari": 1, "Februari": 2, "Maret": 3, "April": 4, "Mei": 5, "Juni": 6, "Juli": 7, "Agustus": 8,
         "September": 9, "Oktober": 10, "November": 11, "Desember": 12, "Tahunan": 12}[per]
    ym = th * 100 + m
    for batas, nama in ((199004, "IHK 1977/78=100"), (199801, "IHK 1988/89=100"), (200401, "IHK 1996=100"),
                        (200806, "IHK 2002=100"), (201401, "IHK 2007=100"), (999999, "IHK 2012=100")):
        if ym < batas:
            return nama
    raise ValueError


# ---------------------------------------------------------------- konfigurasi dataset (urutan = prioritas)
# kode: nama berkas CSV. wil: 'vervar' (baris = wilayah) atau 'nasional' (baris bukan wilayah, masuk rincian).
# rinc: sumbu yang digabung ke rincian. nas: regex label vervar yang dipertahankan. persen: cek 0-100.
D = []
def add(kode, var, nama, seri, **kw):
    D.append(dict(kode=kode, var=var, nama=nama, seri=seri, **kw))

S10 = "Seri 2010 (tahun dasar 2010)"
add("pdrb_prov_adhk", 2267, "PDRB triwulanan harga konstan 2010 menurut lapangan usaha, provinsi", S10, tingkat="provinsi",
    catatan="Kode wilayah 2 digit (11=Aceh dst) sesuai API; tidak ada baris Indonesia. Tahunan = angka tahunan terbitan BPS.")
add("pdrb_prov_adhb", 2268, "PDRB triwulanan harga berlaku menurut lapangan usaha, provinsi", S10, tingkat="provinsi",
    catatan="Kode wilayah 2 digit sesuai API; tidak ada baris Indonesia.")
add("pdb_nasional_lu", 65, "PDB menurut lapangan usaha (harga konstan 2010 dan harga berlaku), nasional", S10, wil="nasional",
    rinc=["vervar", "turvar"], catatan="rincian = lapangan usaha (termasuk sub-sektor) | jenis harga.")
add("pdrb_kabkota_adhk", 2775, "PDRB triwulanan harga konstan 2010, 17 kategori lapangan usaha, kab/kota",
    "Seri 2010 ADHK, 17 kategori LU (tabel 2775)", persen=False)
add("pdrb_kabkota_adhk", 2534, "PDRB triwulanan harga konstan 2010, agregat 3 sektor + PDRB, kab/kota",
    "Seri 2010 ADHK, agregat Primer/Sekunder/Tersier (tabel 2534)")
add("pdrb_kabkota_adhb", 2776, "PDRB triwulanan harga berlaku, 17 kategori lapangan usaha, kab/kota",
    "Seri 2010 ADHB, 17 kategori LU (tabel 2776)")
add("pdrb_kabkota_adhb", 2533, "PDRB triwulanan harga berlaku, agregat 3 sektor + PDRB, kab/kota",
    "Seri 2010 ADHB, agregat Primer/Sekunder/Tersier (tabel 2533)")
add("penduduk_nasional", 1975, "Jumlah penduduk pertengahan tahun, nasional", "Sensus + proyeksi gabungan (tabel BPS 1975)", wil="nasional")
add("penduduk_provinsi", 1886, "Jumlah penduduk proyeksi menurut provinsi dan jenis kelamin",
    "Proyeksi Penduduk 2015-2045 (hasil SUPAS 2015)")
add("penduduk_provinsi", 2781, "Jumlah penduduk menurut provinsi dan jenis kelamin (SUPAS 2025)", "SUPAS 2025", satuan="Jiwa",
    catatan="Satuan tidak tertulis di API; Jiwa dari besaran nilai (Indonesia 284,7 juta). Berbeda dengan 1886 yang dalam Ribu Jiwa.")
add("penduduk_provinsi", 2131, "Jumlah penduduk hasil SP2020 menurut wilayah dan jenis kelamin", "Sensus Penduduk 2020 (SP2020)")
add("penduduk_kabkota", 2790, "Jumlah penduduk menurut kab/kota dan kelompok umur",
    "Proyeksi hasil SP2020", satuan="Jiwa",
    catatan="Satuan tidak tertulis di API; Jiwa dari besaran nilai. Memuat baris provinsi dan nasional di samping kab/kota; rincian = kelompok umur (TOTAL = jumlah terbitan).")
add("tpt_provinsi", 543, "Tingkat Pengangguran Terbuka menurut provinsi", "Sakernas (tabel 543)", persen=True,
    catatan="Catatan BPS: 2011-2013 backcast penimbang proyeksi; 2018-2020 backcast penimbang SUPAS 2015; 1986-1998 tanpa Timor Timur; 1995 Sakernas tidak dilaksanakan; 2000 tanpa Maluku. Sampai 2004 tahunan, sejak 2005 Februari dan Agustus.")
add("tpt_kabkota", 2824, "Tingkat Pengangguran Terbuka menurut jenis kelamin dan kab/kota",
    lambda th, per: "Sakernas 2017, penimbang berbeda dari tabel provinsi 543 (tabel 2824)" if th == 2017 else "Sakernas (tabel 2824)",
    persen=True, satuan="Persen",
    catatan="Angka tahunan = Agustus. Baris provinsi 2018-2025 sama persis dengan tabel 543 Agustus; 2017 berbeda di 32 dari 35 provinsi, jadi 2017 seri sendiri dan jangan disambung.")
add("tpt_triwulan_provinsi", 2562, "Tingkat Pengangguran Terbuka menurut provinsi, triwulanan", "Sakernas triwulanan (tabel 2562)", persen=True, satuan="Persen",
    catatan="Februari, Mei, Agustus, November. Mei dan November hanya ada di tabel ini.")
add("tpak_provinsi", 2396, "Tingkat Partisipasi Angkatan Kerja menurut provinsi", "Sakernas (tabel 2396)", persen=True)
add("angkatan_kerja_provinsi", 2394, "Angkatan kerja (bekerja, penganggur, jumlah) menurut provinsi", "Sakernas (tabel 2394)",
    catatan="rincian = Bekerja / Jumlah Pengangguran / Jumlah AK / % Bekerja terhadap AK (persen ini turunan, terbitan BPS).")
add("angkatan_kerja_provinsi", 2395, "Bukan angkatan kerja menurut provinsi", "Sakernas (tabel 2395)")
add("pekerja_sektor_provinsi", 2333, "Penduduk 15+ yang bekerja menurut provinsi dan lapangan usaha", "Sakernas (tabel 2333)")
add("pekerja_sektor_kabkota", 2825, "Penduduk 15+ yang bekerja menurut kab/kota dan lapangan usaha", "Sakernas (tabel 2825)")
add("upah_provinsi", 583, "Rata-rata upah/gaji bersih sebulan buruh menurut provinsi dan jenis pekerjaan", "Sakernas (tabel 583)")
add("miskin_persen_provinsi", 192, "Persentase penduduk miskin (P0) menurut provinsi dan daerah", "Susenas, metode garis kemiskinan BPS (tabel 192)", persen=True)
add("miskin_persen_kabkota", 621, "Persentase penduduk miskin (P0) menurut kab/kota", "Susenas (tabel 621)", persen=True)
add("miskin_jumlah_provinsi", 185, "Jumlah penduduk miskin (ribu jiwa) menurut provinsi dan daerah", "Susenas (tabel 185)", satuan="Ribu Jiwa")
add("miskin_jumlah_kabkota", 619, "Jumlah penduduk miskin (ribu jiwa) menurut kab/kota", "Susenas (tabel 619)", satuan="Ribu Jiwa")
add("garis_kemiskinan_provinsi", 195, "Garis kemiskinan menurut provinsi dan daerah", "Susenas (tabel 195)", satuan="Rupiah/Kapita/Bulan")
add("gini_provinsi", 98, "Gini ratio menurut provinsi dan daerah", "Susenas (tabel 98)", satuan="Rasio (0-1)")
add("garis_kemiskinan_kabkota", 624, "Garis kemiskinan menurut kab/kota", "Susenas (tabel 624)",
    catatan="Memuat juga baris provinsi (kode kelipatan 100). Jember 2004 = 102 di sumber (mustahil), tidak dikoreksi. 2012-2014 = September, 2015 ke atas = Maret.")
add("miskin_p1_kabkota", 622, "Indeks kedalaman kemiskinan (P1) menurut kab/kota", "Susenas (tabel 622)",
    catatan="Satuan tidak tertulis di API (kosong). Memuat juga baris provinsi. Tanpa cek 0-100: Sorong (9202) 2004 = 117,7 di sumber (mustahil untuk P1), tidak dikoreksi.")
add("miskin_p2_kabkota", 623, "Indeks keparahan kemiskinan (P2) menurut kab/kota", "Susenas (tabel 623)", persen=True,
    catatan="Satuan tidak tertulis di API (kosong). Memuat juga baris provinsi.")
add("miskin_p1_provinsi", 503, "Indeks kedalaman kemiskinan (P1) menurut provinsi dan daerah", "Susenas (tabel 503)", persen=True)
add("miskin_p2_provinsi", 504, "Indeks keparahan kemiskinan (P2) menurut provinsi dan daerah", "Susenas (tabel 504)", persen=True)
# seri nasional panjang (1996/1999-): tabel provinsi di atas baru mulai 2007
add("miskin_nasional", 184, "Persentase penduduk miskin (P0) menurut daerah, nasional", "Susenas (tabel 184)", wil="nasional", persen=True, satuan="Persen")
add("miskin_nasional", 183, "Jumlah penduduk miskin menurut daerah, nasional", "Susenas (tabel 183)", wil="nasional")
add("miskin_nasional", 182, "Garis kemiskinan (Rp/kapita/bulan) menurut daerah, nasional", "Susenas (tabel 182)", wil="nasional", satuan="Rupiah/kapita/bulan")
add("miskin_nasional", 198, "Indeks kedalaman kemiskinan (P1) menurut daerah, nasional", "Susenas (tabel 198)", wil="nasional", persen=True)
add("miskin_nasional", 199, "Indeks keparahan kemiskinan (P2) menurut daerah, nasional", "Susenas (tabel 199)", wil="nasional", persen=True)
XT = ("Respons memuat kunci data tanpa label (turvar 686-694, nilai ~1000x lebih besar, mirip angka versi lama dalam juta Rp) "
      "pada tahun terdaftar di kolom 'kunci cocok != isi'; tidak dipakai karena tidak berlabel.")
add("pdrb_pengeluaran_adhk", 533, "PDRB harga konstan 2010 menurut pengeluaran, provinsi", S10, catatan=XT)
add("pdrb_pengeluaran_adhb", 534, "PDRB harga berlaku menurut pengeluaran, provinsi", S10, catatan=XT)
IHKN = "Indeks Harga Konsumen"
add("ihk", 2, "IHK umum, nasional (tabel lama, banyak tahun dasar)", seri_ihk, nas=r"^INDONESIA$", satuan="Indeks",
    catatan="Tabel memuat beberapa tahun dasar berurutan; kolom seri menandai tahun dasar per bulan (batas dari catatan BPS).")
add("ihk", 1709, "IHK umum 90 kota, nasional (2018=100)", "IHK 2018=100", nas=r"^INDONESIA$", satuan="Indeks")
add("ihk", 2245, "IHK umum 150 kab/kota, nasional (2022=100)", "IHK 2022=100", nas=r"^INDONESIA$", satuan="Indeks",
    catatan="Kode nasional dari API = 151 (bukan 9999).")
add("ihk", 2261, "IHK 38 provinsi (2022=100)", "IHK 2022=100", satuan="Indeks")
add("inflasi_nasional", 1, "Inflasi bulanan (m-to-m) nasional; periode 'Tahunan' = inflasi tahunan (Des ke Des)", seri_ihk,
    nas=r"^INDONESIA$", satuan="Persen",
    catatan="Resmi BPS, bukan dihitung. Periode Januari..Desember = m-to-m; 'Tahunan' = tahun kalender. Seri = tahun dasar IHK.")
add("inflasi_nasional", 2263, "Inflasi tahunan (y-on-y) nasional (2022=100)", "IHK 2022=100", nas=r"^INDONESIA$", satuan="Persen",
    catatan="Periode bulanan = y-on-y bulan itu.")
add("ekspor_nasional", 196, "Nilai ekspor, nasional", "BPS ekspor-impor (tabel 196)", wil="nasional")
add("impor_nasional", 497, "Nilai impor, nasional", "BPS ekspor-impor (tabel 497)", wil="nasional")
add("investasi_pma", 1840, "Realisasi investasi PMA menurut provinsi (tahunan; proyek & investasi)", "Realisasi tahunan s.d. 2023 (tabel 1840)")
add("investasi_pma", 2381, "Realisasi investasi PMA triwulanan menurut lokasi - jumlah investasi", "Realisasi triwulanan (tabel 2381)")
add("investasi_pma", 2379, "Realisasi investasi PMA triwulanan menurut lokasi - jumlah proyek", "Realisasi triwulanan (tabel 2379)")
add("investasi_pmdn", 793, "Realisasi investasi PMDN menurut lokasi - jumlah investasi (tahunan)", "Realisasi tahunan s.d. 2023 (tabel 793)")
add("investasi_pmdn", 794, "Realisasi investasi PMDN menurut lokasi - jumlah proyek (tahunan)", "Realisasi tahunan s.d. 2023 (tabel 794)")
add("investasi_pmdn", 2373, "Realisasi investasi PMDN triwulanan menurut lokasi - jumlah investasi", "Realisasi triwulanan (tabel 2373)")
add("investasi_pmdn", 2374, "Realisasi investasi PMDN triwulanan menurut lokasi - jumlah proyek", "Realisasi triwulanan (tabel 2374)")
add("akb_provinsi", 2810, "Angka kematian bayi menurut provinsi (SUPAS)", "SUPAS 2025 (tabel 2810)", satuan="per 1.000 kelahiran hidup")
add("akb_provinsi", 1584, "Angka kematian bayi menurut provinsi (SDKI)", "SDKI (tabel 1584)", satuan="per 1.000 kelahiran hidup")
add("akb_kabkota", 2811, "Angka kematian bayi menurut kab/kota (SUPAS)", "SUPAS 2025 (tabel 2811)", satuan="per 1.000 kelahiran hidup")
# ---- tujuan 3, kurasi 2026-12-21 (lihat data/kurasi_indikator.md dan data/usulan_tujuan3.md)
add("akba_provinsi", 1373, "Angka kematian balita menurut provinsi (SDKI)", "SDKI (tabel 1373)", satuan="per 1.000 kelahiran hidup")
add("akba_provinsi", 2814, "Angka kematian balita menurut provinsi (SUPAS)", "SUPAS 2025 (tabel 2814)", satuan="per 1.000 kelahiran hidup")
add("akba_kabkota", 2800, "Angka kematian balita menurut kab/kota (SUPAS)", "SUPAS 2025 (tabel 2800)", satuan="per 1.000 kelahiran hidup")
add("persalinan_nakes_provinsi", 1345, "Persalinan ditolong tenaga kesehatan terlatih, provinsi (3.1.2)", "Susenas (tabel 1345)", persen=True, satuan="Persen")
add("persalinan_faskes_provinsi", 1350, "Persalinan di fasilitas kesehatan, provinsi", "Susenas (tabel 1350)", persen=True, satuan="Persen")
add("imunisasi_campak_provinsi", 211, "Balita yang mendapat imunisasi campak, provinsi", "Susenas (tabel 211)", persen=True, satuan="Persen",
    catatan="Judul: pernah mendapat imunisasi campak; definisi API: dua dosis sesuai jadwal. Belum dipastikan mana yang benar.")
add("malaria_provinsi", 1393, "Insiden malaria per 1.000 penduduk, provinsi (3.3.3)", "Kemenkes (tabel 1393)", satuan="per 1.000 penduduk")
add("merokok_provinsi", 1435, "Persentase merokok penduduk umur 15+ , provinsi (3.a.1)", "Susenas (tabel 1435)", persen=True, satuan="Persen",
    catatan="Catatan BPS: sejak 2025 pertanyaan merokok Susenas untuk umur >=15 (sebelumnya >=10), ada patahan seri.")
add("merokok_kabkota", 2644, "Persentase merokok penduduk umur 15+, kab/kota (3.a.1)", "Susenas (tabel 2644)", persen=True, satuan="Persen")
add("unmet_need_kesehatan_provinsi", 1402, "Unmet need pelayanan kesehatan, provinsi (3.8.1.a)", "Susenas (tabel 1402)", persen=True, satuan="Persen")
add("keluhan_kesehatan_provinsi", 222, "Penduduk yang mempunyai keluhan kesehatan sebulan terakhir, provinsi", "Susenas (tabel 222)", persen=True, satuan="Persen")
add("kontrasepsi_provinsi", 218, "Wanita kawin 15-49 tahun yang sedang menggunakan alat KB, provinsi", "Susenas (tabel 218)", persen=True, satuan="Persen")
add("aps_provinsi", 301, "Angka Partisipasi Sekolah menurut provinsi dan kelompok umur", "Susenas (tabel 301)", persen=True, satuan="Persen")
add("apk_provinsi", 303, "Angka Partisipasi Kasar menurut provinsi dan jenjang", "Susenas (tabel 303)", satuan="Persen")
add("apm_provinsi", 304, "Angka Partisipasi Murni menurut provinsi dan jenjang", "Susenas (tabel 304)", persen=True, satuan="Persen")
add("sanitasi_kabkota", 2748, "Rumah tangga dengan akses sanitasi layak, kab/kota (SDGs 6.2.1)", "Susenas (tabel 2748)", persen=True)
add("air_minum_kabkota", 2830, "Rumah tangga dengan akses air minum layak, kab/kota", "Susenas (tabel 2830)", persen=True)
add("hunian_layak_kabkota", 2699, "Rumah tangga dengan hunian layak, kab/kota (SDGs 11.1.1.a)", "Susenas (tabel 2699)", persen=True)
add("listrik_kabkota", 2832, "Rumah tangga yang menggunakan listrik, kab/kota", "Susenas (tabel 2832)", persen=True,
    catatan="Judul BPS: menggunakan listrik. Nilai provinsi dan nasional 2021-2025 sama persis dengan listrik_provinsi (var 772), jadi 772 bisa dipakai untuk tahun sebelum 2021. Memuat juga baris provinsi dan nasional.")
add("listrik_provinsi", 772, "Rumah tangga dengan sumber penerangan utama listrik, provinsi", "Susenas (tabel 772)", persen=True,
    catatan="Judul BPS: sumber penerangan utama listrik. Nilai 2021-2025 sama persis dengan listrik_kabkota (var 2832).")
add("jkn_provinsi", 2279, "Penduduk yang memiliki jaminan kesehatan JKN, provinsi", "Susenas (tabel 2279)", persen=True)
add("rumah_sertifikat_provinsi", 2281, "Rumah tangga milik sendiri dengan sertifikat tanah, provinsi", "Susenas (tabel 2281)", persen=True)
add("sanitasi_provinsi", 847, "Rumah tangga dengan akses sanitasi layak, provinsi", "Susenas (tabel 847)", persen=True)
add("air_minum_provinsi", 845, "Rumah tangga dengan akses air minum layak, provinsi", "Susenas (tabel 845)", persen=True)
add("energi_terbarukan_nasional", 1824, "Bauran energi terbarukan, nasional", "Bauran energi (tabel 1824)", wil="nasional", persen=True)
add("emisi_grk_nasional", 2287, "Emisi GRK menurut gas dan lapangan usaha (neraca fisik), nasional", "Neraca emisi (tabel 2287)", wil="nasional",
    rinc=["vervar", "turvar"], catatan="rincian = jenis gas | lapangan usaha.")

def seri_asi(th, per):
    if th == 2018: return "Integrasi Susenas Maret 2018 dan Riskesdas 2018 (catatan BPS tabel 1340)"
    if th >= 2025: return "Susenas, metode 2025 (BPS mengubah metode penghitungan mulai 2025)"
    return "Susenas (tabel 1340), 2015-2017 dan 2019-2024"

def seri_ntp(th, per):
    return "NTP 2018=100" if th >= 2020 else "NTP 2019 (tahun dasar tidak tertulis; catatan BPS: 2018=100 berlaku mulai Januari 2020)"

PANGAN = "Persen. Papua dipecah: 34 provinsi sampai 2023, 38 mulai 2024."
add("pou_provinsi", 1473, "Prevalensi ketidakcukupan konsumsi pangan, provinsi", "Susenas (catatan BPS tabel 1473)", persen=True, satuan="Persen",
    catatan="Catatan BPS hanya 'Sumber: Susenas'; metode dan definisi tidak tertulis di API. Periode `Tahun`. 34 provinsi sampai 2023, 38 mulai 2024, plus baris nasional.")
add("pou_kabkota", 2269, "Prevalensi ketidakcukupan konsumsi pangan, kab/kota", "Tabel BPS 2269 (sumber tidak tertulis di API)", persen=True, satuan="Persen",
    catatan="Catatan BPS kosong: sumber dan metode tidak tertulis. Tidak ada baris provinsi atau nasional. Kode Papua memakai struktur baru di semua tahun.")
add("rawan_pangan_provinsi", 1474, "Kerawanan pangan sedang atau berat (FIES), provinsi", "Susenas, skala FIES (tabel 1474)", persen=True, satuan="Persen",
    catatan="Definisi BPS: bagian penduduk yang mengalami kerawanan pangan sedang atau parah menurut Food Insecurity Experience Scale setidaknya sekali dalam 12 bulan terakhir. Plus baris nasional.")
add("stunting_provinsi", 1325, "Balita pendek dan sangat pendek, provinsi", "Pemantauan Status Gizi, Profil Kesehatan (catatan BPS tabel 1325)", persen=True, satuan="Persen",
    catatan="rincian = Pendek | Sangat Pendek (dua kategori terpisah, bukan jumlah). Catatan BPS: 'Pemantauan Status Gizi, Profil Kesehatan Indonesia, KEMENKES', sama untuk semua tahun; sumber 2018 tidak dibedakan di API. Bukan angka SSGI/SKI.")
add("gizi_lebih_provinsi", 1761, "Balita obesitas (BB/TB) usia 0-59 bulan, provinsi", "Buku Saku Pemantauan Status Gizi, Kemenkes (catatan BPS tabel 1761)", persen=True, satuan="Persen",
    catatan="Catatan BPS: sumber Buku Saku Pemantauan Status Gizi, KEMENKES. Plus baris nasional.")
add("asi_eksklusif_provinsi", 1340, "Bayi di bawah 6 bulan yang mendapat ASI eksklusif, provinsi", seri_asi, persen=True, satuan="Persen",
    catatan="Catatan BPS: sumber Susenas; angka 2015 disesuaikan dengan penghitungan 2016; angka 2018 dari integrasi Susenas Maret 2018 dan Riskesdas 2018; angka 2025 dan 2026 memakai metode baru (tambahan rincian 24 jam terakhir tanpa makanan padat, setengah padat, dan lunak). Kolom seri memisahkan 2018 dan 2025-2026; apakah 2015-2017 dan 2019-2024 sepenuhnya sebanding tidak tertulis.")
add("ntp_provinsi", 1741, "Nilai Tukar Petani (2018=100) menurut subsektor, provinsi", seri_ntp, satuan="Indeks",
    catatan="Satuan tidak tertulis di API (kosong); Indeks dari judul. Periode = bulan. Catatan BPS: tahun dasar 2018=100 mulai Januari 2020; 38 provinsi mulai Februari 2024. Tahun 2019 ada di tabel tetapi tahun dasarnya tidak tertulis, jangan disambung dengan 2020 ke atas tanpa cek.")
add("padi_provinsi", 1498, "Padi: luas panen (ha), produksi (ton), produktivitas (ku/ha), provinsi", "Statistik tanaman pangan, luas panen metode KSA (catatan BPS tabel 1498)",
    catatan="Satuan di rincian (ha, ton, ku/ha); satuan tabel kosong di API. Kualitas produksi = Gabah Kering Giling (GKG). Luas panen mulai 2018 memakai Kerangka Sampel Area (KSA), menggantikan eye estimate. Produktivitas dari ubinan GKP dikonversi ke GKG. Catatan BPS: tabel ini diskontinu, digantikan tabel bulanan mulai Maret 2025.")

# ---------------------------------------------------------------- jaringan
KEY = ""
def mask(s): return s.replace(KEY, "***") if KEY else s
GAGAL = []

def api(path, name):
    f = os.path.join(RAW, name)
    if os.path.exists(f):
        try:
            return json.load(open(f))
        except Exception:
            os.remove(f)
    err = ""
    for i in range(7):
        time.sleep(0.3 if i == 0 else 2 * i)
        try:
            req = urllib.request.Request(f"{BASE}{path}/key/{KEY}/", headers={"User-Agent": UA})
            body = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
            assert KEY not in body, "kunci muncul di respons"
            d = json.loads(body)
            if d.get("status") == "OK":
                with open(f, "w") as fh:
                    fh.write(body)
                return d
            err = "status " + str(d.get("status")) + " " + mask(str(d.get("message", "")))[:80]
        except Exception as e:  # pesan galat dimasker agar tidak memuat URL/kunci
            err = type(e).__name__ + " " + mask(str(e))[:80]
    GAGAL.append((path, err))
    return None


def tahun_daftar(var):
    out, p = [], 1
    while True:
        d = api(f"list/model/th/domain/0000/var/{var}/page/{p}", f"th_var{var}_p{p}.json")
        if d is None or len(d.get("data", [])) < 2:
            return None if d is None else out
        out += d["data"][1]
        if p >= d["data"][0]["pages"]:
            return out
        p += 1


def clean(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(s or "")))).strip()
def tidak_ada(lst): return len(lst) == 1 and (clean(lst[0]["label"]).lower() == "tidak ada" or str(lst[0]["val"]) == "0" and len(clean(lst[0]["label"])) < 4)


def angka(v):
    if isinstance(v, bool): return None
    if isinstance(v, (int, float)): return format(Decimal(repr(v)), "f")
    if isinstance(v, str):
        try: return format(Decimal(v.strip()), "f")
        except Exception: return None
    return None


def tingkat_dari(cfg, kode, label):
    if cfg.get("tingkat", "auto") != "auto": return cfg["tingkat"]
    if label.upper() == "INDONESIA" or str(kode) == "9999": return "nasional"
    return "provinsi" if int(kode) % 100 == 0 else "kabkota"


def decode(cfg, d, diag):
    """Bangun semua kombinasi kunci dari daftar label; cocokkan dengan datacontent."""
    var = cfg["var"]
    assert len(d["var"]) == 1 and int(d["var"][0]["val"]) == var, f"var di respons {var} tidak cocok"
    dc = d["datacontent"]; rows = []; cocok = 0
    VV, TV, TH, TT = d["vervar"], d["turvar"], d["tahun"], d["turtahun"]
    nas = re.compile(cfg["nas"]) if cfg.get("nas") else None
    for v in VV:
        vl = clean(v["label"])
        if nas and not nas.search(vl): continue
        for t in TV:
            for y in TH:
                for p in TT:
                    k = f"{v['val']}{var}{t['val']}{y['val']}{p['val']}"
                    if k not in dc: continue
                    cocok += 1
                    n = angka(dc[k])
                    if n is None: diag["bukan_angka"] += 1; continue
                    if cfg.get("wil") == "nasional":
                        kw, w, tk = "9999", "Indonesia", "nasional"
                    else:
                        kw, w, tk = str(v["val"]), vl, tingkat_dari(cfg, v["val"], vl)
                    ax = {"vervar": vl, "turvar": clean(t["label"])}
                    rinc = cfg.get("rinc") or (["turvar"] if cfg.get("wil") != "nasional" else ["vervar", "turvar"])
                    parts = [ax[a] for a in rinc if not (a == "turvar" and tidak_ada(TV)) and ax[a]]
                    th = int(clean(y["label"])); per = clean(p["label"])
                    seri = cfg["seri"](th, per) if callable(cfg["seri"]) else cfg["seri"]
                    rows.append([kw, w, tk, " | ".join(parts), th, per, n, seri, var])
    if not nas:
        diag["cocok"] += cocok; diag["isi"] += len(dc)
        if cocok != len(dc): diag["tidak_cocok"].append((d["tahun"][0]["label"], cocok, len(dc)))
    return rows


def ambil_cfg(cfg):
    var = cfg["var"]
    ys = tahun_daftar(var)
    if ys is None: return None, {"gagal": "daftar tahun"}
    diag = dict(bukan_angka=0, cocok=0, isi=0, tidak_cocok=[], kosong=[], tahun_terdaftar=[y["th"] for y in ys], gagal=[], judul="", satuan="")

    def one(y):
        return y, api(f"list/model/data/lang/ind/domain/0000/var/{var}/th/{y['th_id']}", f"data_var{var}_th{y['th_id']}.json")
    rows = []
    with ThreadPoolExecutor(3) as ex:
        for y, d in ex.map(one, ys):
            if d is None: diag["gagal"].append(y["th"]); continue
            if d.get("data-availability") != "available" or "datacontent" not in d: diag["kosong"].append(y["th"]); continue
            diag["judul"] = clean(d["var"][0]["label"]); diag["satuan"] = d["var"][0].get("unit") or ""
            diag["catatan_api"] = clean(d["var"][0].get("note"))[:300]
            rows += decode(cfg, d, diag)
    return rows, diag


def jalankan(pilih):
    global KEY
    KEY = _key()
    if not KEY: sys.exit("Set BPS_API_KEY atau BPS_API_KEY_FILE")
    os.makedirs(RAW, exist_ok=True)
    perkode = defaultdict(list); kat = []; diagall = {}
    hari = date.today().isoformat()
    kodes = []
    for cfg in D:
        if pilih and cfg["kode"] not in pilih: continue
        if cfg["kode"] not in kodes: kodes.append(cfg["kode"])
    for kode in kodes:
        rows_k = []; kat_k = []
        for cfg in [c for c in D if c["kode"] == kode]:
            rows, diag = ambil_cfg(cfg)
            diagall[f"{kode}:{cfg['var']}"] = diag
            if rows is None: print(f"GAGAL {kode} var {cfg['var']}"); continue
            ths = sorted({r[4] for r in rows})
            catat = [cfg.get("catatan", "")]
            if diag["kosong"]: catat.append("Tahun terdaftar tanpa data: " + ",".join(diag["kosong"]))
            if diag["gagal"]: catat.append("Tahun gagal diunduh: " + ",".join(diag["gagal"]))
            if diag["tidak_cocok"]: catat.append(f"{len(diag['tidak_cocok'])} berkas-tahun: kunci cocok != isi datacontent")
            if diag["bukan_angka"]: catat.append(f"{diag['bukan_angka']} nilai bukan angka dilewati")
            kat_k.append([kode, cfg["nama"], cfg["var"], diag["judul"], cfg.get("satuan") or diag["satuan"],
                          "+".join(sorted({r[2] for r in rows})), ths[0] if ths else "", ths[-1] if ths else "", len(rows),
                          "; ".join(sorted({r[7] for r in rows})), " ".join(c for c in catat if c),
                          f"{BASE}list/model/data/lang/ind/domain/0000/var/{cfg['var']}/th/{{th_id}}", hari])
            rows_k += rows
            print(f"{kode} var {cfg['var']}: {len(rows)} nilai, tahun {ths[0] if ths else '-'}-{ths[-1] if ths else '-'}"
                  f"{' kosong=' + str(diag['kosong']) if diag['kosong'] else ''}{' gagal=' + str(diag['gagal']) if diag['gagal'] else ''}", flush=True)
        if rows_k:
            rows_k.sort(key=lambda r: (r[8], r[7], r[0], r[3], r[4], r[5]))
            with open(os.path.join(DATA, f"{kode}.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f); w.writerow(COLS); w.writerows(rows_k)
        # katalog: gabung dengan baris kode lain yang sudah ada
        kp = os.path.join(DATA, "katalog.csv"); lama = []
        if os.path.exists(kp):
            lama = [r for r in csv.reader(open(kp, encoding="utf-8"))][1:]
            lama = [r for r in lama if r[0] != kode]
        urut = {c["kode"]: i for i, c in reversed(list(enumerate(D)))}
        allk = sorted(lama + kat_k, key=lambda r: (urut.get(r[0], 999), int(r[2]) if str(r[2]).isdigit() else 0, str(r[2])))  # var_id non-BPS berupa teks
        with open(kp, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(KATCOLS); w.writerows(allk)
    dp = os.path.join(DATA, "diagnostik.json")
    old = json.load(open(dp)) if os.path.exists(dp) else {}
    old.update(diagall); json.dump(old, open(dp, "w"), ensure_ascii=False, indent=0)
    if GAGAL: print("Permintaan gagal setelah 7 percobaan:", [g[0] for g in GAGAL])


# ---------------------------------------------------------------- cek
def baca(kode):
    with open(os.path.join(DATA, f"{kode}.csv"), encoding="utf-8") as f: return list(csv.DictReader(f))

def cek():
    random.seed(7)
    ada = [c["kode"] for c in D if os.path.exists(os.path.join(DATA, c["kode"] + ".csv"))]
    ada = list(dict.fromkeys(ada)); total = 0
    print("== 1. duplikat, angka, rentang persen")
    for kode in ada:
        R = baca(kode); total += len(R)
        ks = [(r["kode_wilayah"], r["rincian"], r["tahun"], r["periode"], r["seri"], r["var_id"]) for r in R]
        assert len(ks) == len(set(ks)), f"duplikat di {kode}"
        for r in R: float(r["nilai"])
        if any(c["kode"] == kode and c.get("persen") for c in D):
            for r in R:
                if any(c["var"] == int(r["var_id"]) and c.get("persen") for c in D):
                    assert 0 <= float(r["nilai"]) <= 100, (kode, r)
    print(f"OK: {len(ada)} berkas, {total} baris, tanpa duplikat, semua nilai numerik, persen dalam 0-100")
    print("== 2. jumlah wilayah per tahun")
    for kode in ada:
        R = baca(kode); per = defaultdict(lambda: defaultdict(set))
        for r in R: per[(r["var_id"], r["tingkat"])][int(r["tahun"])].add(r["kode_wilayah"])
        for (v, tk), by in sorted(per.items()):
            cnt = {y: len(s) for y, s in by.items()}
            ys = sorted(cnt); mod = max(set(cnt.values()), key=list(cnt.values()).count)
            diff = {y: c for y, c in cnt.items() if c != mod}
            hilang = [y for y in range(ys[0], ys[-1] + 1) if y not in cnt]
            print(f"{kode} var{v} {tk}: tahun {ys[0]}-{ys[-1]}, wilayah modus {mod}; menyimpang {dict(sorted(diff.items())) or '-'}; tahun tanpa data di tengah {hilang or '-'}")
    print("== 3. spot-check 10 nilai terhadap JSON mentah")
    pool = []
    for kode in ada:
        R = baca(kode); pool += [(kode, r) for r in random.sample(R, min(len(R), 12))]
    ok = 0
    for kode, r in random.sample(pool, 10):
        var = int(r["var_id"]); cfg = next(c for c in D if c["kode"] == kode and c["var"] == var); hit = None
        for fp in glob.glob(os.path.join(RAW, f"data_var{var}_th*.json")):
            d = json.load(open(fp))
            if "datacontent" not in d or clean(d["tahun"][0]["label"]) != r["tahun"]: continue
            for v in d["vervar"]:
                for t in d["turvar"]:
                    for p in d["turtahun"]:
                        if clean(p["label"]) != r["periode"]: continue
                        ax = {"vervar": clean(v["label"]), "turvar": clean(t["label"])}
                        rinc = cfg.get("rinc") or (["turvar"] if cfg.get("wil") != "nasional" else ["vervar", "turvar"])
                        rr = " | ".join(ax[a] for a in rinc if not (a == "turvar" and tidak_ada(d["turvar"])) and ax[a])
                        kw = "9999" if cfg.get("wil") == "nasional" else str(v["val"])
                        if kw == r["kode_wilayah"] and rr == r["rincian"]:
                            hit = d["datacontent"].get(f"{v['val']}{var}{t['val']}{d['tahun'][0]['val']}{p['val']}")
        assert hit is not None and float(hit) == float(r["nilai"]), (kode, r, hit)
        ok += 1; print("  cocok", kode, r["kode_wilayah"], r["rincian"][:30], r["tahun"], r["periode"], r["nilai"])
    print(f"OK: {ok}/10 cocok dengan mentah")
    print("== 6. ringkasan data per tabel")
    dg = json.load(open(os.path.join(DATA, "diagnostik.json")))
    for c in D:
        if c["kode"] not in ada: continue
        R = [r for r in baca(c["kode"]) if int(r["var_id"]) == c["var"]]
        yr = sorted({int(r["tahun"]) for r in R}); lst = dg[f"{c['kode']}:{c['var']}"]["tahun_terdaftar"]
        last = sorted({r["periode"] for r in R if int(r["tahun"]) == yr[-1]})
        print(f"{c['kode']} var{c['var']}: {len(R)} nilai; terdaftar {len(lst)} tahun, berisi data {len(yr)}: {yr[0]}-{yr[-1]}; periode tahun terakhir {last}")
    print("== 7. nilai yang berulang (indikasi isi sel salah di API), tabel kemiskinan nasional")
    R = [r for r in baca("miskin_jumlah_provinsi") if r["kode_wilayah"] == "9999" and r["periode"].startswith("Semester 2")]
    g = defaultdict(list)
    for r in R: g[(r["rincian"], r["nilai"])].append(r["tahun"])
    print("  ", {k: v for k, v in g.items() if len(v) >= 3})
    pdrb_cek(ada)


def pdrb_cek(ada):
    print("== 4. PDRB")
    def idx(kode):
        d = defaultdict(dict)
        for r in baca(kode): d[(r["kode_wilayah"], int(r["tahun"]), r["periode"])][r["rincian"]] = float(r["nilai"])
        return d
    TOT = "Produk Domestik Regional Bruto"; nasi = {}
    for jenis, kp, hn in (("ADHK", "pdrb_prov_adhk", "Harga Konstan 2010"), ("ADHB", "pdrb_prov_adhb", "Harga Berlaku")):
        if kp not in ada: continue
        P = idx(kp); print(f"-- {jenis}: provinsi")
        sel = []
        for k, v in P.items():
            sek = sum(x for r, x in v.items() if r != TOT)
            sel.append(((v[TOT] - sek) / v[TOT], v[TOT] - sek, k))
        sel.sort()
        print(f"  total - jumlah 17 sektor, relatif thd total: min {sel[0][0]:.4f}, median {sel[len(sel)//2][0]:.4f}, maks {sel[-1][0]:.4f} "
              f"(jumlah 17 sektor = total terbitan, selisih hanya pembulatan)")
        assert max(abs(x[0]) for x in sel) < 1e-4, "jumlah sektor provinsi menyimpang dari total"
        for lab, kd in (("DKI Jakarta", "31"), ("Jawa Barat", "32"), ("Jawa Timur", "35"), ("Kalimantan Timur", "64")):
            for th in (2015, 2024):
                v = P.get((kd, th, "Tahunan"))
                if v: print(f"  {lab} {th} Tahunan: total {v[TOT]:.2f}, jumlah sektor {sum(x for r, x in v.items() if r != TOT):.2f}")
        dif = []
        for (kd, th, per), v in P.items():
            if per != "Tahunan": continue
            q = [P.get((kd, th, f"Triwulan {x}")) for x in ("I", "II", "III", "IV")]
            if any(z is None for z in q): continue
            for r, a in v.items(): dif.append((abs(a - sum(z[r] for z in q)) / abs(a) if a else 0, abs(a - sum(z[r] for z in q)), kd, th, r[:20]))
        dif.sort(reverse=True)
        print(f"  jumlah 4 triwulan vs Tahunan ({len(dif)} pasangan): selisih relatif maks {dif[0][0]:.5f} ({dif[0][2:]}), median {dif[len(dif)//2][0]:.6f}")
        print("   5 terbesar:", [(round(d[0], 5), round(d[1], 2), d[2], d[3], d[4]) for d in dif[:5]])
        if "pdb_nasional_lu" in ada:
            N = defaultdict(dict)
            for r in baca("pdb_nasional_lu"):
                a, b = r["rincian"].split(" | ")
                if b == hn: N[(int(r["tahun"]), r["periode"])][a] = float(r["nilai"])
            g = []
            for (th, per), nv in N.items():
                s = [v[TOT] for (kd, t2, p2), v in P.items() if t2 == th and p2 == per]
                if len(s) >= 30 and "C. PRODUK DOMESTIK BRUTO" in nv: g.append(((sum(s) - nv["C. PRODUK DOMESTIK BRUTO"]) / nv["C. PRODUK DOMESTIK BRUTO"], th, per, len(s), sum(s), nv["C. PRODUK DOMESTIK BRUTO"]))
            g.sort()
            print(f"  jumlah provinsi vs PDB nasional ({len(g)} periode): selisih relatif min {g[0][0]:.4f} ({g[0][1]} {g[0][2]}), maks {g[-1][0]:.4f} ({g[-1][1]} {g[-1][2]})")
            for x in g:
                if x[1] in (2015, 2020, 2024) and x[2] == "Tahunan": print(f"   {x[1]} Tahunan: {x[3]} prov, jumlah {x[4]:.1f} vs PDB {x[5]:.1f}, selisih {x[0]*100:.2f}%")
            nasi[jenis] = N
    if "pdb_nasional_lu" in ada:
        print("-- PDB nasional: 17 sektor vs NTB; NTB + pajak vs PDB")
        sekt = lambda a: re.match(r"^[A-Q]\. |^R,S,T,U\. |^M,N\. ", a) and "NILAI TAMBAH" not in a and "PAJAK" not in a and "PRODUK DOMESTIK" not in a
        mx1 = mx2 = 0; n = 0
        for jenis, N in nasi.items():
            for k, v in N.items():
                if "A. NILAI TAMBAH BRUTO ATAS HARGA DASAR" not in v: continue
                s = sum(x for a, x in v.items() if sekt(a)); n += 1
                mx1 = max(mx1, abs(s - v["A. NILAI TAMBAH BRUTO ATAS HARGA DASAR"]) / v["A. NILAI TAMBAH BRUTO ATAS HARGA DASAR"])
                mx2 = max(mx2, abs(v["A. NILAI TAMBAH BRUTO ATAS HARGA DASAR"] + v["B. PAJAK DIKURANG SUBSIDI ATAS PRODUK"] - v["C. PRODUK DOMESTIK BRUTO"]) / v["C. PRODUK DOMESTIK BRUTO"])
        print(f"  {n} periode: selisih relatif maks sektor-vs-NTB {mx1:.6f}; NTB+pajak-vs-PDB {mx2:.6f}")
    if "pdrb_kabkota_adhb" in ada and "pdrb_prov_adhb" in ada:
        P = idx("pdrb_prov_adhb"); K = defaultdict(float); n = defaultdict(int)
        for r in baca("pdrb_kabkota_adhb"):
            if r["var_id"] == "2533" and r["rincian"] == "PDRB" and r["periode"] == "Tahunan" and r["tingkat"] == "kabkota":
                K[(r["kode_wilayah"][:2], int(r["tahun"]))] += float(r["nilai"]); n[(r["kode_wilayah"][:2], int(r["tahun"]))] += 1
        g = sorted(((K[k] - P[(k[0], k[1], "Tahunan")][TOT]) / P[(k[0], k[1], "Tahunan")][TOT], k, n[k]) for k in K if (k[0], k[1], "Tahunan") in P)
        print(f"-- jumlah kab/kota (var 2533, PDRB Tahunan) vs total provinsi: {len(g)} provinsi-tahun, selisih relatif min {g[0][0]:.4f} {g[0][1:]}, maks {g[-1][0]:.4f} {g[-1][1:]}, median {g[len(g)//2][0]:.4f}")
        print("   |selisih| > 2%:", [(round(x[0], 3), x[1], x[2]) for x in g if abs(x[0]) > 0.02])
    ihk_cek()


def ihk_cek():
    """Indeks nasional (var 2) vs inflasi m-to-m resmi (var 1) dalam seri yang sama; lonjakan di batas tahun dasar."""
    print("== 5. IHK nasional vs inflasi bulanan resmi")
    I = {(int(r["tahun"]), r["periode"]): (float(r["nilai"]), r["seri"]) for r in baca("ihk") if r["var_id"] == "2"}
    F = {(int(r["tahun"]), r["periode"]): float(r["nilai"]) for r in baca("inflasi_nasional") if r["var_id"] == "1"}
    bln = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
    seq = [(y, m) for y in range(1979, 2020) for m in bln]; bad = []; n = 0; jump = []
    for a, b in zip(seq, seq[1:]):
        if a not in I or b not in I: continue
        if I[a][1] != I[b][1]:
            jump.append((b[0], b[1], I[a][0], I[b][0])); continue
        if b not in F: continue
        n += 1; impl = (I[b][0] / I[a][0] - 1) * 100
        if abs(impl - F[b]) > 0.6: bad.append((b[0], b[1], I[a][0], I[b][0], round(impl, 2), F[b]))
    print(f"  {n} bulan dibandingkan (indeks bulat, toleransi 0,6 poin); tidak konsisten: {len(bad)}")
    print("  contoh/semua:", bad[:25])
    print("  batas tahun dasar (indeks sebelum -> sesudah):", jump)
    assert len(jump) == 5 and [(j[0], j[1]) for j in jump] == [(1990, "April"), (1998, "Januari"), (2004, "Januari"), (2008, "Juni"), (2014, "Januari")], "batas seri IHK tidak sesuai lonjakan indeks"

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "cek": cek()
    elif a and a[0] == "ambil": jalankan(set(a[1:]))
    else: sys.exit(__doc__)
