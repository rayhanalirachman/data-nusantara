#!/usr/bin/env python3
"""SDG tujuan 6 (air & sanitasi), 7 (energi), 8 (pekerjaan & ekonomi) dari BPS WebAPI (domain 0000).
Memakai fungsi ambil_bps.py (tidak menulis ulang), pola sama dengan ambil_bps_tujuan5.py.
  BPS_API_KEY_FILE=/path/key python3 ambil_bps_tujuan6_8.py ambil   # tulis data/<kode>.csv + fragmen katalog
  python3 ambil_bps_tujuan6_8.py cek                                 # assert + ringkasan + banding dengan seri UN
Beda dengan tujuan 5: data/katalog.csv TIDAK ditulis; baris katalog masuk ke KATALOG_OUT (digabung manual).
Berkas yang sudah ada di data/ dan bukan buatan skrip ini tidak ditimpa (ambil berhenti untuk kode itu)."""
import csv, json, os, sys
from collections import defaultdict
from datetime import date
import ambil_bps as B

KATALOG_OUT = os.environ.get("KATALOG_OUT", "data/raw/katalog_tujuan6_8.csv")
NAS = dict(wil="nasional")  # tabel tanpa wilayah: sumbu vervar (jenis kelamin, kuintil, ...) masuk ke rincian
D = []
def add(kode, var, nama, seri, **kw): D.append(dict(kode=kode, var=var, nama=nama, seri=seri, **kw))

P = "Papua dipecah: 34 provinsi sampai 2023, 38 mulai 2024."
PR = "Memuat baris provinsi dan nasional (INDONESIA). " + P
SK = "Susenas"; SA = "Sakernas"
PCT = dict(persen=True, satuan="Persen")
NOUNIT = " Satuan tidak tertulis di API (kosong); Persen dari judul/besaran nilai."
# =============================== TUJUAN 6
add("air_aman_provinsi", 2741, "Rumah tangga dengan layanan air minum dikelola secara aman, provinsi (6.1.1*)", "Susenas (tabel 2741)", **PCT, catatan=PR)
for v, n in ((2742, "daerah"), (2743, "jenis kelamin kepala rumah tangga"), (2744, "kuintil pengeluaran")):
    add("air_aman_nasional", v, f"Rumah tangga dengan layanan air minum dikelola secara aman menurut {n}, nasional (6.1.1*)", f"Susenas (tabel {v})", **PCT, **NAS)
add("sanitasi_aman_provinsi", 2749, "Rumah tangga dengan akses sanitasi aman, provinsi (6.2.1*)", "Susenas (tabel 2749)", **PCT, catatan=PR)
add("sanitasi_aman_provinsi", 2179, "Rumah tangga dengan layanan sanitasi dikelola secara aman menurut provinsi dan tipe daerah", "Susenas (tabel 2179)", **PCT,
    catatan="Seri terpisah dari var 2749 (judul beda: 'dikelola secara aman', ada pemilahan perkotaan/perdesaan); jangan digabung. " + PR)
for v, n in ((2750, "daerah"), (2751, "jenis kelamin kepala rumah tangga"), (2752, "kuintil pengeluaran"), (2589, "kelompok pengeluaran (40% terbawah, 40% menengah, 20% teratas)")):
    add("sanitasi_aman_nasional", v, f"Rumah tangga dengan akses sanitasi aman menurut {n}, nasional (6.2.1*)", f"Susenas (tabel {v})", **PCT, **NAS)
add("cuci_tangan_provinsi", 1273, "Rumah tangga dengan fasilitas cuci tangan dengan sabun dan air, provinsi (6.2.1*)", "Susenas (tabel 1273)", **PCT, catatan=PR)
for v, n in ((1274, "daerah"), (2596, "jenis kelamin kepala rumah tangga"), (2617, "kuintil pengeluaran"), (2623, "kelompok pengeluaran")):
    add("cuci_tangan_nasional", v, f"Rumah tangga dengan fasilitas cuci tangan dengan sabun dan air menurut {n}, nasional (6.2.1*)", f"Susenas (tabel {v})", **PCT, **NAS)
add("cuci_tangan_benar_kabkota", 1813, "Penduduk dengan kebiasaan cuci tangan yang benar menurut kab/kota (satu tahun)", "Tabel BPS 1813 (sumber tidak tertulis; kemungkinan Riskesdas 2018)", **PCT,
    catatan="Hanya tahun 2018. Catatan BPS tidak menyebut sumber; Riskesdas 2018 adalah dugaan yang belum diverifikasi. Memuat baris kab/kota, provinsi dan nasional. Bukan 'fasilitas cuci tangan' (var 1273) tetapi perilaku.")
add("babs_provinsi", 2176, "Rumah tangga yang masih BAB sembarangan (BABS) menurut provinsi dan tipe daerah (6.2.1*)", "Susenas (tabel 2176)", **PCT, catatan=PR)
for v, n in ((2622, "jenis kelamin kepala rumah tangga"), (2624, "kuintil pengeluaran"), (2625, "kelompok pengeluaran")):
    add("babs_nasional", v, f"Rumah tangga yang masih BAB sembarangan menurut {n}, nasional (6.2.1*)", f"Susenas (tabel {v})", **PCT, **NAS)
add("air_layak_daerah_provinsi", 854, "Rumah tangga dengan akses sumber air minum layak menurut provinsi dan klasifikasi desa/kota", "Susenas (tabel 854)", **PCT,
    catatan="Pemilahan perkotaan/perdesaan dari air_minum_provinsi (var 845, total). Seri terpisah; jangan digabung. " + PR)
add("sanitasi_layak_daerah_provinsi", 834, "Rumah tangga dengan akses sanitasi layak menurut provinsi dan klasifikasi desa/kota", "Susenas (tabel 834)", **PCT,
    catatan="Pemilahan perkotaan/perdesaan dari sanitasi_provinsi (var 847, total). Seri terpisah. " + PR)
add("sanitasi_layak_nasional", 1267, "Proporsi rumah tangga dengan layanan sanitasi layak, provinsi (6.2.1 versi lama)", "Susenas (tabel 1267)", **PCT,
    catatan="Memuat baris provinsi dan nasional; dibandingkan dengan sanitasi_provinsi (var 847) di cek (bisa kembar). " + P)
for v, n in ((1270, "daerah"), (1272, "kuintil pengeluaran"), (2746, "jenis kelamin kepala rumah tangga"), (2747, "kelompok pengeluaran")):
    add("sanitasi_layak_nasional", v, f"Rumah tangga dengan akses sanitasi layak menurut {n}, nasional", f"Susenas (tabel {v})", **PCT, **NAS)
add("fasilitas_bab_provinsi", 147, "Rumah tangga menurut provinsi dan fasilitas tempat BAB", "Susenas (tabel 147)", **PCT,
    catatan="rincian = jenis fasilitas (sendiri, bersama/MCK komunal, MCK umum, tidak menggunakan, ...); persen saling melengkapi. " + PR)
add("fasilitas_bab_desa_provinsi", 1104, "Desa/kelurahan menurut penggunaan fasilitas BAB sebagian besar keluarga, provinsi", "Podes (tabel 1104)", satuan="Desa",
    catatan="Jumlah desa/kelurahan (bukan persen). Hanya tahun Podes (2014, 2018, 2021, 2024). " + PR)
add("bottom40_provinsi", 1554, "Rumah tangga 40% terbawah dengan akses air minum layak dan berkelanjutan, provinsi", "Susenas (tabel 1554)", **PCT, catatan="2015-2019. " + PR)
add("bottom40_provinsi", 1558, "Rumah tangga 40% terbawah dengan akses sanitasi layak dan berkelanjutan, provinsi", "Susenas (tabel 1558)", **PCT, catatan="2015-2019. " + PR)
add("bottom40_provinsi", 1575, "Rumah tangga 40% terbawah dengan penerangan sumber listrik, provinsi", "Susenas (tabel 1575)", **PCT, catatan="2015-2019. Tujuan 7. " + PR)
add("bottom40_nasional", 1556, "Rumah tangga 40% terbawah dengan akses air minum layak dan berkelanjutan menurut daerah, nasional", "Susenas (tabel 1556)", **PCT, **NAS)
add("bottom40_nasional", 1559, "Rumah tangga 40% terbawah dengan akses sanitasi layak dan berkelanjutan menurut daerah, nasional", "Susenas (tabel 1559)", **PCT, **NAS)
add("bottom40_nasional", 1577, "Rumah tangga 40% terbawah dengan penerangan sumber listrik menurut daerah, nasional (tujuan 7)", "Susenas (tabel 1577)", **PCT, **NAS)
# =============================== TUJUAN 7
add("bahan_bakar_memasak_provinsi", 150, "Rumah tangga menurut provinsi dan bahan bakar utama untuk memasak (dasar 7.1.2)", "Susenas (tabel 150)", **PCT,
    catatan="rincian = bahan bakar (listrik, gas/elpiji, minyak tanah, arang/briket, kayu bakar, ...). Persen 'bersih' (7.1.2) tidak disimpan; hitung dari rincian saat diminta (definisi WHO: listrik, LPG/gas, biogas, etanol; kategori BPS tidak persis sama). " + PR)
add("bahan_bakar_desa_provinsi", 940, "Desa/kelurahan menurut jenis bahan bakar memasak sebagian besar keluarga, provinsi", "Podes (tabel 940)", satuan="Desa",
    catatan="Jumlah desa/kelurahan (bukan persen). Tahun Podes 2018-2025. " + PR)
add("sumber_penerangan_provinsi", 781, "Rumah tangga menurut provinsi dan sumber penerangan (PLN, non-PLN, bukan listrik)", "Susenas (tabel 781)", **PCT,
    catatan="listrik_provinsi (var 772) = PLN + non-PLN; tabel ini memerinci. " + PR)
add("sumber_penerangan_provinsi", 87, "Rumah tangga dengan sumber penerangan utama listrik PLN, provinsi", "Susenas (tabel 87)", **PCT, catatan="Mulai 1993. " + PR)
add("listrik_daerah_provinsi", 853, "Rumah tangga dengan penerangan utama listrik menurut provinsi dan klasifikasi desa/kota", "Susenas (tabel 853)", **PCT, catatan="Pemilahan daerah dari listrik_provinsi (var 772). " + PR)
add("listrik_daerah_provinsi", 856, "Rumah tangga dengan penerangan utama listrik PLN menurut provinsi dan klasifikasi desa/kota", "Susenas (tabel 856)", **PCT, catatan=PR)
add("listrik_desa_provinsi", 950, "Desa/kelurahan menurut keberadaan keluarga pengguna listrik (PLN, non-PLN, tidak ada), provinsi", "Podes (tabel 950)", satuan="Desa",
    catatan="Jumlah desa/kelurahan. Tahun Podes 2018-2025. " + PR)
add("rasio_elektrifikasi_nasional", 1155, "Rasio elektrifikasi, nasional (7.1.1)", "Kementerian ESDM via BPS (tabel 1155)", **PCT, **NAS,
    catatan="Satuan kosong di API; persen dari besaran nilai. Definisi ESDM (rumah tangga berlistrik / total RT dari data PLN) berbeda dengan Susenas (listrik_*); sumber tidak tertulis di API. Tahun terakhir 2022.")
add("rasio_elektrifikasi_nasional", 1156, "Konsumsi listrik per kapita, nasional", "Kementerian ESDM via BPS (tabel 1156)", satuan="MWh/Kapita", **NAS)
add("gas_rumah_tangga_provinsi", 1157, "Rasio penggunaan gas rumah tangga, provinsi", "Tabel BPS 1157 (sumber tidak tertulis; ESDM)", satuan="", catatan="Satuan tidak tertulis di API; definisi tidak tertulis; baca nilai dengan hati-hati. " + PR)
add("energi_primer_nasional", 1158, "Proporsi pasokan energi primer menurut jenis, nasional (7.2)", "ESDM via BPS (tabel 1158)", **PCT, **NAS, catatan="2009-2016 saja.")
add("energi_primer_nasional", 1808, "Intensitas energi primer, nasional (7.3.1)", "ESDM via BPS (tabel 1808)", satuan="BOE/miliar Rp", **NAS)
add("energi_neraca_nasional", 2282, "Penyediaan fisik untuk energi, nasional (neraca energi)", "Neraca energi BPS (tabel 2282)", **NAS, rinc=["vervar", "turvar"], catatan="rincian = jenis energi | asal/produksi. Satuan Peta Joule.")
add("energi_neraca_nasional", 2286, "Penggunaan fisik untuk energi, nasional (neraca energi)", "Neraca energi BPS (tabel 2286)", **NAS, rinc=["vervar", "turvar"], catatan="rincian = jenis energi | pengguna. Satuan Peta Joule.")
add("listrik_pembangkit_provinsi", 859, "Listrik yang didistribusikan menurut provinsi (GWh)", "PLN / BPS Statistik Listrik (tabel 859)", catatan=PR)
add("listrik_pembangkit_provinsi", 864, "Tenaga listrik yang dibangkitkan menurut provinsi (GWh)", "PLN / BPS Statistik Listrik (tabel 864)", catatan=PR)
add("listrik_pembangkit_provinsi", 869, "Kapasitas terpasang pembangkit listrik menurut provinsi (MW)", "PLN / BPS Statistik Listrik (tabel 869)",
    catatan="Satuan Mega Watt (var 859/864 GWh). Terkait 7.b.1. " + PR)
add("listrik_pln_nasional", 321, "Kapasitas terpasang PLN menurut jenis pembangkit, nasional (MW)", "PLN via BPS (tabel 321)", **NAS)
add("listrik_pln_nasional", 314, "Listrik yang didistribusikan kepada pelanggan menurut jenis pelanggan, nasional (GWh)", "PLN via BPS (tabel 314)", **NAS)
add("listrik_pln_nasional", 1786, "Jumlah sambungan jaringan gas untuk rumah tangga, nasional", "Kementerian ESDM via BPS (tabel 1786)", **NAS, catatan="2015-2020. Satuan tidak tertulis (sambungan RT).")
# =============================== TUJUAN 8
add("pekerja_informal_provinsi", 2153, "Proporsi lapangan kerja informal menurut provinsi (8.3.1)", "Sakernas (tabel 2153)", **PCT, catatan="Satuan kosong di API; Persen dari besaran." + " " + PR)
for v, n in ((2154, "daerah"), (2155, "jenis kelamin"), (2156, "kelompok umur"), (2157, "tingkat pendidikan")):
    add("pekerja_informal_nasional", v, f"Proporsi lapangan kerja informal menurut {n}, nasional (8.3.1)", f"Sakernas (tabel {v})", **PCT, **NAS)
add("pekerja_informal_nasional", 2651, "Proporsi lapangan kerja informal menurut status disabilitas, nasional (8.3.1*)", "Sakernas (tabel 2651)", **PCT, **NAS)
add("neet_provinsi", 1186, "Usia muda 15-24 tahun tidak sekolah, bekerja atau pelatihan (NEET), provinsi (8.6.1)", "Sakernas (tabel 1186)", **PCT, catatan=PR)
for v, n in ((2654, "daerah"), (2655, "jenis kelamin"), (2656, "status disabilitas"), (2657, "tingkat pendidikan")):
    add("neet_nasional", v, f"NEET usia 15-24 tahun menurut {n}, nasional (8.6.1*)", f"Sakernas (tabel {v})", **PCT, **NAS)
add("pekerja_anak_provinsi", 2658, "Pekerja anak usia 5-17 tahun menurut provinsi (metadata SDGs global; 8.7.1*)", "Susenas/Sakernas (tabel 2658)", **PCT,
    catatan="Judul BPS menyebut persentase dan jumlah, tetapi API hanya mengembalikan angka persen (0,4-6,2); jumlah anak tidak ada. 2025 hanya 34 provinsi (DKI Jakarta, DI Yogyakarta, Kep. Riau, Papua Barat Daya tidak ada). " + PR)
add("pekerja_anak_provinsi", 2008, "Pekerja anak usia 10-17 tahun menurut provinsi (8.7.1 versi lama)", "Sakernas (tabel 2008)", **PCT,
    catatan="Definisi umur 10-17 berbeda dari var 2658 (5-17); jangan digabung. " + PR)
for v, n in ((2659, "jenis kelamin"), (2660, "status disabilitas"), (2661, "kelompok umur")):
    add("pekerja_anak_nasional", v, f"Pekerja anak usia 5-17 tahun menurut {n}, nasional (8.7.1*)", f"BPS SDGs (tabel {v})", **PCT, **NAS, catatan="Judul menyebut persentase dan jumlah; API hanya memuat persen.")
add("pekerja_anak_nasional", 2009, "Pekerja anak usia 10-17 tahun menurut jenis kelamin, nasional", "Sakernas (tabel 2009)", **PCT, **NAS)
add("setengah_pengangguran_provinsi", 1181, "Tingkat setengah pengangguran menurut provinsi (8.5.2)", "Sakernas (tabel 1181)", **PCT, catatan=PR)
for v, n in ((1182, "daerah"), (1183, "jenis kelamin"), (1184, "tingkat pendidikan"), (1185, "kelompok umur"), (2653, "status disabilitas")):
    add("setengah_pengangguran_nasional", v, f"Tingkat setengah pengangguran menurut {n}, nasional (8.5.2)", f"Sakernas (tabel {v})", **PCT, **NAS)
for v, n in ((1177, "jenis kelamin"), (1178, "daerah"), (1179, "tingkat pendidikan"), (1180, "kelompok umur"), (2652, "status disabilitas")):
    add("tpt_nasional", v, f"Tingkat pengangguran terbuka menurut {n}, nasional (8.5.2)", f"Sakernas (tabel {v})", **PCT, **NAS)
add("tpt_nasional", 1953, "Jumlah (ribu orang) dan persentase penduduk bekerja dan pengangguran, nasional", "Sakernas (tabel 1953)", **NAS, rinc=["vervar", "turvar"],
    catatan="Satuan campur: ribu orang dan persen; rincian = 'Persentase (%)' atau 'Jumlah (Ribu orang)' | Bekerja/Pengangguran.")
add("ump_provinsi", 220, "Upah minimum regional/provinsi (UMP), provinsi", "Kemnaker via BPS (tabel 220)", satuan="Rupiah/Bulan",
    catatan="Berhenti di 2020 di API BPS. Satuan 'Rupiah' tanpa periode di API (bulanan menurut definisi UMP). Tidak ada UMK (kab/kota) di domain nasional BPS. " + P)
add("upah_jam_provinsi", 1172, "Upah rata-rata per jam pekerja menurut provinsi (8.5.1)", "Sakernas (tabel 1172)", satuan="Rupiah/Jam", catatan=PR)
for v, n in ((1173, "daerah"), (1175, "tingkat pendidikan")):
    add("upah_jam_nasional", v, f"Upah rata-rata per jam pekerja menurut {n}, nasional (8.5.1)", f"Sakernas (tabel {v})", satuan="Rupiah/Jam", **NAS)
add("upah_jam_nasional", 1176, "Upah rata-rata per jam pekerja menurut kelompok umur, nasional (8.5.1)", "Sakernas (tabel 1176)", satuan="Rupiah/Jam", **NAS,
    catatan="PERHATIAN: nilai 2021 (10-17) memakai satuan ribu rupiah, bukan rupiah (2020: 9.791 untuk umur 15-19, 2021: 10); tidak dikoreksi. Kalikan 1000 bila dipakai.")
add("upah_jam_nasional", 2758, "Upah rata-rata per jam pekerja menurut jenis pekerjaan, nasional (8.5.1*)", "Sakernas (tabel 2758)", satuan="Ribu Rupiah/Jam", **NAS,
    catatan="Satuan API 'Rupiah/Jam' tetapi besaran nilai 10-60 (mis. 10,18), jadi dibaca ribu rupiah per jam (dugaan dari besaran, tidak ada catatan BPS). Tidak sebanding langsung dengan var 1173/1175 (rupiah).")
add("upah_sektor_provinsi", 2475, "Rata-rata upah/gaji bersih sebulan buruh menurut provinsi dan lapangan usaha 17 sektor (KBLI 2020)", "Sakernas (tabel 2475)", satuan="Rupiah", catatan="Periode Februari/Agustus/Tahunan. " + PR)
add("upah_sektor_provinsi", 2819, "[KBLI 2025] Rata-rata upah/gaji bersih sebulan buruh menurut provinsi dan lapangan usaha 17 sektor", "Sakernas KBLI 2025 (tabel 2819)", satuan="Rupiah", catatan="Klasifikasi KBLI 2025: tidak sebanding langsung dengan var 2475. " + PR)
add("status_pekerjaan_provinsi", 2335, "Penduduk 15+ yang bekerja menurut provinsi dan status pekerjaan utama", "Sakernas (tabel 2335)", satuan="Orang", catatan="Periode Februari/Agustus. " + PR)
add("pdrb_per_kapita_provinsi", 288, "PDRB per kapita menurut provinsi (harga berlaku dan harga konstan 2010)", "BPS PDRB seri 2010 (tabel 288)", satuan="Ribu Rupiah",
    catatan="Tabel terbitan BPS sendiri (bukan dihitung); rincian = Harga Berlaku / Harga Konstan 2010. Memuat baris nasional. " + P)
add("pdrb_per_kapita_provinsi", 296, "Laju pertumbuhan PDRB per kapita harga konstan 2010, provinsi (8.1.1)", "BPS PDRB seri 2010 (tabel 296)", satuan="Persen",
    catatan="Pertumbuhan terbitan BPS (turunan dari var 288 ADHK). Nilai boleh negatif. " + P)
add("hotel_tpk_provinsi", 282, "Tingkat penghunian kamar hotel menurut provinsi (hotel berbintang dan nonbintang/akomodasi lain; 8.9)", "Survei hotel BPS (tabel 282)", **PCT, catatan=PR)
add("hotel_tpk_provinsi", 643, "Tingkat penghunian kamar hotel bintang menurut provinsi", "Survei hotel BPS (tabel 643)", **PCT, catatan="Mungkin tumpang tindih dengan var 282 (hotel berbintang); tidak digabung. " + PR)
add("hotel_tpk_provinsi", 122, "Tingkat penghunian kamar hotel bintang menurut provinsi, bulanan", "Survei hotel BPS (tabel 122)", **PCT, catatan="Periode = bulan dan Tahun. Satuan kosong di API. " + PR)
add("hotel_tpk_provinsi", 777, "Tingkat penghunian kamar hotel nonbintang menurut provinsi", "Survei hotel BPS (tabel 777)", **PCT, catatan=PR)
add("hotel_kamar_provinsi", 307, "Jumlah akomodasi, kamar dan tempat tidur hotel bintang menurut provinsi", "Survei hotel BPS (tabel 307)", catatan="Satuan tidak tertulis (unit); rincian = Akomodasi/Kamar/Tempat Tidur. " + PR)
add("hotel_kamar_provinsi", 309, "Jumlah akomodasi, kamar dan tempat tidur hotel nonbintang menurut provinsi", "Survei hotel BPS (tabel 309)", catatan="Satuan tidak tertulis (unit); rincian = Akomodasi/Kamar/Tempat Tidur. " + PR)
add("wisatawan_nusantara_provinsi", 1189, "Jumlah perjalanan wisatawan nusantara menurut provinsi asal", "Susenas/survei wisnus BPS (tabel 1189)", satuan="Perjalanan", catatan="Periode = bulan/triwulan dan Tahun menurut tabel. " + PR)
add("wisatawan_nusantara_provinsi", 2201, "Jumlah perjalanan wisatawan nusantara menurut provinsi tujuan", "Survei wisnus BPS (tabel 2201)", satuan="Perjalanan", catatan=PR)
add("wisman_nasional", 1017, "Kedatangan wisatawan mancanegara menurut pintu masuk, nasional", "Ditjen Imigrasi/Kemenparekraf via BPS (tabel 1017)", satuan="Orang", **NAS)

KODES = list(dict.fromkeys(c["kode"] for c in D))
# rentang wajar per var di luar persen
RENT = {1155: (0, 100), 1156: (0, 5), 1808: (0, 500), 220: (1e5, 1e7), 1172: (1e3, 2e5), 1173: (1e3, 2e5), 1175: (1e3, 2e5), 1176: (1, 2e5), 2758: (1, 200),
        2475: (1e5, 5e7), 2819: (1e5, 5e7), 288: (1e3, 1e6), 296: (-30, 50)}


def ambil():
    B.KEY = B._key()
    if not B.KEY: sys.exit("Set BPS_API_KEY_FILE")
    os.makedirs(B.RAW, exist_ok=True)
    hari = date.today().isoformat(); baru = []; diagall = {}
    milik = set(json.load(open(MILIK))) if os.path.exists(MILIK) else set()
    for kode in KODES:
        tujuan = os.path.join(B.DATA, f"{kode}.csv")
        if os.path.exists(tujuan) and kode not in milik: print("LEWATI, berkas sudah ada dan bukan buatan skrip ini:", kode); continue
        rows_k = []; kat_k = []
        for cfg in [c for c in D if c["kode"] == kode]:
            rows, diag = B.ambil_cfg(cfg)
            diagall[f"{kode}:{cfg['var']}"] = diag
            if rows is None: print("GAGAL", kode, cfg["var"]); continue
            ths = sorted({r[4] for r in rows})
            catat = [cfg.get("catatan", "")]
            if diag["kosong"]: catat.append("Tahun terdaftar tanpa data: " + ",".join(diag["kosong"]))
            tk_ = sorted(set(diag["tahun_terdaftar"]) - {str(t) for t in ths})
            if tk_: catat.append("Tahun terdaftar di API tetapi datacontent kosong (tidak ada angka): " + ",".join(tk_) + ".")
            if diag["gagal"]: catat.append("Tahun gagal diunduh: " + ",".join(diag["gagal"]))
            if diag["tidak_cocok"]: catat.append(f"{len(diag['tidak_cocok'])} berkas-tahun: kunci cocok != isi datacontent")
            if diag["bukan_angka"]: catat.append(f"{diag['bukan_angka']} nilai bukan angka dilewati")
            kat_k.append([kode, cfg["nama"], cfg["var"], diag["judul"], cfg.get("satuan") if cfg.get("satuan") is not None else diag["satuan"],
                          "+".join(sorted({r[2] for r in rows})), ths[0] if ths else "", ths[-1] if ths else "", len(rows),
                          "; ".join(sorted({r[7] for r in rows})), " ".join(c for c in catat if c),
                          f"{B.BASE}list/model/data/lang/ind/domain/0000/var/{cfg['var']}/th/{{th_id}}", hari])
            rows_k += rows
            print(f"{kode} var {cfg['var']}: {len(rows)} nilai, {ths[0] if ths else '-'}-{ths[-1] if ths else '-'}"
                  f"{' kosong=' + str(diag['kosong']) if diag['kosong'] else ''}{' gagal=' + str(diag['gagal']) if diag['gagal'] else ''}", flush=True)
        if rows_k:
            rows_k.sort(key=lambda r: (r[8], r[7], r[0], r[3], r[4], r[5]))
            with open(tujuan, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f); w.writerow(B.COLS); w.writerows(rows_k)
            milik.add(kode); json.dump(sorted(milik), open(MILIK, "w"))
            baru += kat_k
    os.makedirs(os.path.dirname(KATALOG_OUT), exist_ok=True)
    with open(KATALOG_OUT, "w", newline="", encoding="utf-8") as f:  # fragmen; bukan data/katalog.csv
        w = csv.writer(f); w.writerow(B.KATCOLS); w.writerows(baru)
    json.dump(diagall, open(os.environ.get("DIAG_OUT", "/dev/null"), "w"), ensure_ascii=False)
    if B.GAGAL: print("Permintaan gagal:", [g[0] for g in B.GAGAL])


MILIK = os.environ.get("MILIK", "data/raw/tujuan6_8_milik.json")


def cek():
    import statistics
    UN = list(csv.DictReader(open(os.path.join(B.DATA, "sdg_nasional_un.csv"), encoding="utf-8")))
    print("== 1. duplikat, angka, rentang")
    tot = 0
    for kode in KODES:
        R = B.baca(kode); tot += len(R)
        ks = [(r["kode_wilayah"], r["rincian"], r["tahun"], r["periode"], r["seri"], r["var_id"]) for r in R]
        assert len(ks) == len(set(ks)), f"duplikat di {kode}"
        for r in R:
            c = next(c for c in D if c["kode"] == kode and c["var"] == int(r["var_id"])); x = float(r["nilai"])
            if c.get("persen") and "Jumlah" not in r["rincian"]: assert 0 <= x <= 100, (kode, r)
            if c["var"] in RENT: assert RENT[c["var"]][0] <= x <= RENT[c["var"]][1], (kode, r)
            if not c.get("persen") and c["var"] not in RENT and c["var"] not in (296, 2282, 2286): assert x >= 0, (kode, r)
        nol = defaultdict(int)
        for r in R:
            if float(r["nilai"]) == 0: nol[r["var_id"]] += 1
        print(f"OK {kode}: {len(R)} baris" + (f"; nilai 0 per var (tidak dikoreksi): {dict(nol)}" if nol else ""))
    print(f"total {tot} baris di {len(KODES)} berkas, tanpa duplikat, semua numerik, persen 0-100, rentang lain OK")
    print("== 2. jumlah wilayah per tahun (var tingkat: tahun:jumlah)")
    for kode in KODES:
        per = defaultdict(lambda: defaultdict(set))
        for r in B.baca(kode): per[(r["var_id"], r["tingkat"])][int(r["tahun"])].add(r["kode_wilayah"])
        for (v, tk), by in sorted(per.items()):
            if tk in ("provinsi", "kabkota"): print(f"{kode} var{v} {tk}: ", " ".join(f"{y}:{len(s)}" for y, s in sorted(by.items())))
    print("== 3. konsistensi internal")
    def idx(kode, var, key=("kode_wilayah", "rincian", "tahun", "periode")):
        return {tuple(r[k] for k in key): float(r["nilai"]) for r in B.baca(kode) if r["var_id"] == str(var)}
    # 3a. fasilitas BAB (147): jumlah kategori = 100 per provinsi-tahun
    S = defaultdict(float)
    for (kw, rc, th, p), x in idx("fasilitas_bab_provinsi", 147).items():
        if rc != "Jumlah": S[(kw, th, p)] += x
    d = [abs(v - 100) for v in S.values()]
    print(f"3a fasilitas BAB (147): kategori (tanpa 'Jumlah') per provinsi-tahun, selisih dari 100: maks {max(d):.2f}, median {statistics.median(d):.2f}, n={len(d)}")
    S = defaultdict(float)
    for (kw, rc, th, p), x in idx("bahan_bakar_memasak_provinsi", 150).items():
        if rc != "Jumlah": S[(kw, th, p)] += x
    d = [abs(v - 100) for v in S.values()]
    print(f"3a' bahan bakar memasak (150): kategori per provinsi-tahun, selisih dari 100: maks {max(d):.2f}, median {statistics.median(d):.2f}, n={len(d)}")
    # 3b. sumber penerangan 781: PLN + non-PLN + bukan listrik = Jumlah (100)
    I = idx("sumber_penerangan_provinsi", 781); G = defaultdict(float)
    for (kw, rc, th, p), x in I.items():
        if rc != "Jumlah" and "Jumlah" not in rc: G[(kw, th, p)] += x
    d = [abs(v - 100) for v in G.values()]
    print(f"3b sumber penerangan (781): komponen tanpa 'Jumlah', selisih dari 100: maks {max(d):.2f}, median {statistics.median(d):.2f}, n={len(d)}")
    # 3c. 781 PLN + non-PLN vs listrik_provinsi 772
    L = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("listrik_provinsi") if r["var_id"] == "772"}
    d = []
    for (kw, rc, th, p), x in I.items():
        if rc == "Listrik PLN" and (kw, th) in L:
            n = I.get((kw, "Listrik Non-PLN", th, p))
            if n is not None: d.append((abs(x + n - L[(kw, th)]), kw, th))
    d.sort(reverse=True)
    print(f"3c 781 PLN+non-PLN vs listrik_provinsi var 772: {len(d)} pasangan, selisih maks {d[0]}, median {statistics.median(x[0] for x in d):.3f}")
    # 3d. 1267 vs sanitasi_provinsi 847
    A = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("sanitasi_provinsi") if r["var_id"] == "847"}
    Bq = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("sanitasi_layak_nasional") if r["var_id"] == "1267"}
    d = [(abs(Bq[k] - A[k]), k) for k in Bq if k in A]; d.sort(reverse=True)
    print(f"3d sanitasi layak 1267 vs 847: {len(d)} pasangan; sama persis {sum(1 for x in d if x[0] == 0)}; selisih > 0,05: {[(round(x[0], 2), x[1]) for x in d if x[0] > 0.05][:12]}")
    # 3e. 854/834 (Perkotaan+Perdesaan) vs 845/847 total
    for kd, var, ref, rv in (("air_layak_daerah_provinsi", 854, "air_minum_provinsi", "845"), ("sanitasi_layak_daerah_provinsi", 834, "sanitasi_provinsi", "847")):
        T = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca(ref) if r["var_id"] == rv}
        X = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca(kd) if r["var_id"] == str(var) and r["rincian"] == "Perkotaan+Perdesaan"}
        d = sorted(((abs(X[k] - T[k]), k) for k in X if k in T), reverse=True)
        print(f"3e {kd} (K+D) vs {ref}: {len(d)} pasangan; selisih maks {d[0]}, sama persis {sum(1 for x in d if x[0] == 0)}")
    # 3f. TPT nasional: bekerja + pengangguran persen = 100
    Z = defaultdict(float)
    for r in B.baca("tpt_nasional"):
        if r["var_id"] == "1953" and r["rincian"].startswith("Persentase"): Z[(r["tahun"], r["periode"])] += float(r["nilai"])
    print("3f 1953: bekerja% + pengangguran% per periode: min", min(Z.values()), "maks", max(Z.values()), f"({len(Z)} periode)")
    # 3g. PDRB per kapita ADHK-laju vs perubahan ADHK
    K = {(r["kode_wilayah"], int(r["tahun"])): float(r["nilai"]) for r in B.baca("pdrb_per_kapita_provinsi") if r["var_id"] == "288" and r["rincian"] == "Harga Konstan 2010"}
    Lj = {(r["kode_wilayah"], int(r["tahun"])): float(r["nilai"]) for r in B.baca("pdrb_per_kapita_provinsi") if r["var_id"] == "296"}
    d = sorted(((abs(100 * (K[(k[0], k[1])] / K[(k[0], k[1] - 1)] - 1) - Lj[k]), k) for k in Lj if (k[0], k[1] - 1) in K and k in K), reverse=True)
    print(f"3g laju 296 vs 100 x (288 ADHK t / t-1 - 1): {len(d)} pasangan; selisih maks {d[0]}, median {statistics.median(x[0] for x in d):.3f}; >0.1: {[(round(x[0], 2), x[1]) for x in d if x[0] > 0.1]}")
    print("== 4. banding nasional dengan seri UN (sdg_nasional_un.csv) dan angka resmi")
    def un(kd, th):
        return [(r["rincian"][:70], r["nilai"]) for r in UN if r["seri_kode"] == kd and r["tahun"] == str(th)]
    def bps(kode, var, rinc, th, kw="9999"):
        return [r["nilai"] for r in B.baca(kode) if r["var_id"] == str(var) and r["rincian"] == rinc and r["tahun"] == str(th) and r["kode_wilayah"] == kw]
    print("6.1.1 air aman: BPS 2742 2023", [(r["rincian"], r["nilai"]) for r in B.baca("air_aman_nasional") if r["var_id"] == "2742" and r["tahun"] == "2023"], "| UN SH_H2O_SAFE 2022-2024", un("SH_H2O_SAFE", 2022), un("SH_H2O_SAFE", 2023), un("SH_H2O_SAFE", 2024))
    print("6.2.1 sanitasi aman: BPS 2750 2024", [(r["rincian"], r["nilai"]) for r in B.baca("sanitasi_aman_nasional") if r["var_id"] == "2750" and r["tahun"] == "2024"], "| UN SH_SAN_SAFE", un("SH_SAN_SAFE", 2022), un("SH_SAN_SAFE", 2023), un("SH_SAN_SAFE", 2024))
    print("BABS: BPS 2176 nasional 2023", [(r["rincian"], r["nilai"]) for r in B.baca("babs_provinsi") if r["kode_wilayah"] == "9999" and r["tahun"] == "2023"], "| UN SH_SAN_DEFECT 2022/2023", un("SH_SAN_DEFECT", 2022), un("SH_SAN_DEFECT", 2023))
    print("Cuci tangan: BPS 1274 2022", [(r["rincian"], r["nilai"]) for r in B.baca("cuci_tangan_nasional") if r["var_id"] == "1274" and r["tahun"] == "2022"], "| UN SH_SAN_HNDWSH 2022", un("SH_SAN_HNDWSH", 2022), "2023", un("SH_SAN_HNDWSH", 2023))
    print("7.1.1 elektrifikasi: BPS 1155 2022", bps("rasio_elektrifikasi_nasional", 1155, "Indonesia", 2022), "| UN EG_ACS_ELEC 2022", un("EG_ACS_ELEC", 2022), "| Susenas listrik 2022 nasional", [r["nilai"] for r in B.baca("listrik_provinsi") if r["var_id"] == "772" and r["kode_wilayah"] == "9999" and r["tahun"] == "2022"])
    print("7.1.2 bahan bakar bersih: BPS 150 nasional 2023 (listrik + gas/elpiji)", [(r["rincian"], r["nilai"]) for r in B.baca("bahan_bakar_memasak_provinsi") if r["kode_wilayah"] == "9999" and r["tahun"] == "2023" and r["rincian"] in ("Listrik", "Gas/Elpiji")], "| UN EG_EGY_CLEAN 2022/2023", un("EG_EGY_CLEAN", 2022), un("EG_EGY_CLEAN", 2023))
    print("8.3.1 informal: BPS 2153 nasional 2023", bps("pekerja_informal_provinsi", 2153, "", 2023), "| UN SL_ISV_IFEM 2023", un("SL_ISV_IFEM", 2023), "(UN = pekerjaan informal non-pertanian di ILO atau total, lihat rincian)")
    print("8.6.1 NEET: BPS 1186 nasional 2023", bps("neet_provinsi", 1186, "", 2023), "| UN, 2023", un("SL_TLF_NEET", 2023))
    print("8.7.1 pekerja anak: BPS 2658 nasional 2023", [(r["rincian"], r["nilai"]) for r in B.baca("pekerja_anak_provinsi") if r["var_id"] == "2658" and r["kode_wilayah"] == "9999" and r["tahun"] == "2023"], "| UN SL_TLF_CHLDEA 2023/2021", un("SL_TLF_CHLDEA", 2023), un("SL_TLF_CHLDEA", 2021))
    print("8.5.2 TPT: BPS tpt_nasional 1177 2023", [(r["rincian"], r["nilai"]) for r in B.baca("tpt_nasional") if r["var_id"] == "1177" and r["tahun"] == "2023"], "| UN SL_TLF_UEM 2023", un("SL_TLF_UEM", 2023))
    print("8.5.1 upah per jam: BPS 1173 2023 K+D", [(r["rincian"], r["nilai"]) for r in B.baca("upah_jam_nasional") if r["var_id"] == "1173" and r["tahun"] == "2023"], "| UN 8.5.1 (SE_... / EAR_HHR) 2023", [(r["seri_kode"], r["nilai"]) for r in UN if r["indikator"] == "8.5.1" and r["tahun"] == "2023"][:3])
    print("8.1.1 PDRB per kapita: BPS 296 nasional 2023", bps("pdrb_per_kapita_provinsi", 296, "", 2023), "| UN NY_GDP_PCAP 2023", un("NY_GDP_PCAP", 2023), un("NY_GDP_PCAP", 2022))
    print("seri UN indikator 6/7/8 yang ada:", sorted({(r["indikator"], r["seri_kode"]) for r in UN if r["indikator"][:2] in ("6.", "7.", "8.")}))


if __name__ == "__main__":
    {"ambil": ambil, "cek": cek}[sys.argv[1]]()
