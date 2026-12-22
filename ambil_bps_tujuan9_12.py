#!/usr/bin/env python3
"""SDG tujuan 9-12 (industri & infrastruktur, kesenjangan, kota & permukiman, konsumsi & sampah).
Memakai fungsi ambil_bps.py (tidak menulis ulang). Jalankan dengan `python3 -I` (berkas unduhan tidak dipercaya):
  BPS_API_KEY_FILE=/path/key python3 -I ambil_bps_tujuan9_12.py ambil [kode ...]  # BPS WebAPI -> data/<kode>.csv
  python3 -I ambil_bps_tujuan9_12.py sipsn      # SIPSN KLH (non-BPS): baca beranda yang sudah diunduh di data/raw/tujuan9_12/sipsn/
  python3 -I ambil_bps_tujuan9_12.py cek        # assert + ringkasan + banding dengan UN / angka resmi
Katalog TIDAK ditulis ke data/katalog.csv; barisnya ke berkas fragmen (KAT_OUT) untuk digabung manual.
Berkas data/<kode>.csv yang bukan buatan skrip ini (tidak ada di data/raw/tujuan9_12/dibuat.json) tidak ditimpa."""
import csv, glob, html, json, os, re, sys
from collections import defaultdict
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # python3 -I tidak menaruh folder skrip di sys.path
import ambil_bps as B

KAT_OUT = "data/raw/katalog_tujuan9_12.csv"
RAW9 = os.path.join(B.RAW, "tujuan9_12")
MANIFES = os.path.join(RAW9, "dibuat.json")
SIPSN_HTML = os.path.join(RAW9, "sipsn", "beranda_sipsn_2026-12-19.html")
NAS = dict(wil="nasional")  # tabel tanpa wilayah: sumbu vervar (kategori) masuk ke rincian
D = []
def add(kode, var, nama, seri, **kw): D.append(dict(kode=kode, var=var, nama=nama, seri=seri, **kw))

P = "Papua dipecah: 34 provinsi sampai 2023, 38 mulai 2024."
KK = "Memuat baris kab/kota, provinsi (kode kelipatan 100) dan nasional (INDONESIA). Kode kab/kota lama dan baru (pemekaran, Kota Sorong, Kaltara) bisa sama-sama ada."
PV = "Memuat baris provinsi dan nasional (INDONESIA). " + P
PODES = "PODES (sensus desa, BPS)"
# ------------------------------------------------------------------ TUJUAN 9
add("jalan_nasional", 50, "Panjang jalan menurut tingkat kewenangan (negara, provinsi, kabupaten/kota), nasional (9.1.1, pendukung)", "Kementerian PUPR (tabel 50)", satuan="km", **NAS,
    catatan="Hanya nasional; panjang jalan kab/kota tidak ada di domain pusat BPS (hanya di tabel provinsi tertentu, tidak seragam).")
add("jalan_nasional", 51, "Panjang jalan menurut jenis permukaan (aspal, bukan aspal), nasional (9.1.1, pendukung)", "Kementerian PUPR (tabel 51)", satuan="km", **NAS)
add("jalan_nasional", 1198, "Persentase panjang jalan nasional menurut kondisi mantap/tidak mantap (9.1.1, pendukung)", "Kementerian PUPR (tabel 1198)", persen=True, satuan="Persen", **NAS)
add("jalan_nasional", 1197, "Persentase kondisi mantap jalan nasional (9.1.1, pendukung)", "Kementerian PUPR (tabel 1197)", persen=True, satuan="Persen", **NAS,
    catatan="Tumpang tindih dengan var 1198 (rentang tahun beda); jangan digabung.")
add("industri_mikro_kecil_provinsi", 440, "Jumlah perusahaan industri skala mikro dan kecil menurut provinsi (9.2, 9.3)", "Survei Industri Mikro dan Kecil, BPS (tabel 440)", satuan="Unit", catatan=PV + " Rincian = Mikro / Kecil.")
add("industri_mikro_kecil_provinsi", 441, "Jumlah tenaga kerja industri skala mikro dan kecil menurut provinsi (9.2.2, pendukung)", "Survei Industri Mikro dan Kecil, BPS (tabel 441)", satuan="Orang")
add("industri_mikro_kecil_provinsi", 442, "Nilai input industri skala mikro dan kecil menurut provinsi", "Survei Industri Mikro dan Kecil, BPS (tabel 442)", satuan="Juta Rupiah")
add("industri_mikro_kecil_provinsi", 443, "Nilai output industri skala mikro dan kecil menurut provinsi", "Survei Industri Mikro dan Kecil, BPS (tabel 443)", satuan="Juta Rupiah")
add("industri_mikro_kecil_provinsi", 444, "Nilai tambah (harga pasar) industri skala mikro dan kecil menurut provinsi (9.3.1, pendukung)", "Survei Industri Mikro dan Kecil, BPS (tabel 444)", satuan="Juta Rupiah")
add("industri_besar_sedang_nasional", 200, "Jumlah perusahaan industri besar dan sedang (IBS) menurut subsektor KBLI 2 digit, KBLI 2020 (9.2)", "Survei Tahunan Perusahaan Industri Manufaktur (STPIM) (tabel 200)", satuan="Unit", **NAS,
    catatan="Hanya nasional. Industri besar-sedang per provinsi/kab/kota hanya ada di tabel domain provinsi tertentu. Baris 'JUMLAH' = total.")
add("industri_besar_sedang_nasional", 730, "Jumlah tenaga kerja IBS menurut subsektor, KBLI 2020 (9.2.2, pendukung)", "Survei Tahunan Perusahaan Industri Manufaktur (STPIM) (tabel 730)", satuan="Orang", **NAS)
add("industri_besar_sedang_nasional", 743, "Nilai tambah (harga pasar) IBS menurut subsektor, KBLI 2020 (9.2.1, pendukung)", "Survei Tahunan Perusahaan Industri Manufaktur (STPIM) (tabel 743)", satuan="Milyar Rupiah", **NAS)
add("manufaktur_provinsi", 2755, "Proporsi tenaga kerja pada sektor industri manufaktur menurut provinsi (9.2.2)", "Sakernas (tabel 2755)", persen=True, satuan="Persen", catatan=PV)
add("manufaktur_provinsi", 1214, "Proporsi nilai tambah sektor industri manufaktur terhadap PDRB menurut provinsi (9.2.1)", "BPS (tabel 1214)", persen=True, satuan="Persen",
    catatan="Satuan tidak tertulis di API; nilai 0-100 sehingga dibaca persen. " + PV)
add("sinyal_bts_desa_provinsi", 1675, "Desa/kelurahan yang menerima sinyal telepon seluler lemah, menurut provinsi dan daerah (9.c.1, pendukung)", PODES + ", tabel 1675", satuan="Desa", catatan=PV + " Rincian = Perkotaan/Perdesaan/Perkotaan+Perdesaan. Hanya provinsi (PODES kab/kota tidak ada di domain pusat).")
add("sinyal_bts_desa_provinsi", 1676, "Desa/kelurahan yang menerima sinyal telepon seluler kuat, menurut provinsi dan daerah (9.c.1, pendukung)", PODES + ", tabel 1676", satuan="Desa")
add("sinyal_bts_desa_provinsi", 1677, "Desa/kelurahan yang memiliki menara BTS, menurut provinsi dan daerah (9.c.1, pendukung)", PODES + ", tabel 1677", satuan="Desa")
add("sinyal_bts_desa_provinsi", 1686, "Desa/kelurahan yang memiliki menara BTS menurut provinsi dan penerimaan sinyal (kuat/lemah/tidak ada) (9.c.1, pendukung)", PODES + ", tabel 1686", satuan="Desa",
    catatan="Jumlah desa dengan BTS saja (bukan semua desa); rincian = kategori sinyal.")
add("industri_desa_provinsi", 949, "Desa/kelurahan menurut keberadaan dan jenis industri kecil dan mikro, provinsi (9.3, pendukung)", PODES + ", tabel 949", satuan="Desa", catatan=PV + " Rincian = jenis industri.")
add("penumpang_provinsi", 2022, "Jumlah penumpang domestik moda kapal menurut provinsi (datang/berangkat) (9.1.2)", "SIMOPPEL pelabuhan, BPS (tabel 2022)", satuan="Orang", catatan=PV + " Rincian = Datang / Berangkat.")
add("penumpang_provinsi", 2024, "Jumlah penumpang domestik moda pesawat terbang menurut provinsi (datang/berangkat) (9.1.2)", "Laporan tahunan bandara, BPS (tabel 2024)", satuan="Orang")
add("penumpang_provinsi", 2027, "Jumlah penumpang internasional moda pesawat terbang menurut provinsi (datang/berangkat) (9.1.2)", "Laporan tahunan bandara, BPS (tabel 2027)", satuan="Orang")
add("barang_bongkar_muat_provinsi", 2753, "Jumlah bongkar muat barang moda kapal menurut provinsi (9.1.2*)", "BPS SDGs 2025 (tabel 2753)", satuan="KG", catatan=PV + " Rincian = Bongkar / Muat. Satuan KG sesuai API, tetapi nilai nasional ~399.000.000 (2021) terlalu kecil untuk kg (setara 399 ribu ton) dan wajar untuk ton (399 juta ton): satuan sebenarnya kemungkinan ton, belum diverifikasi.")
add("barang_bongkar_muat_provinsi", 2754, "Jumlah bongkar muat barang moda pesawat terbang menurut provinsi (9.1.2*)", "BPS SDGs 2025 (tabel 2754)", satuan="KG")
add("kereta_api_nasional", 72, "Jumlah penumpang kereta api, nasional (9.1.2)", "PT KAI (tabel 72)", satuan="Ribu Orang", **NAS)
add("kereta_api_nasional", 73, "Jumlah barang melalui kereta api menurut pulau, nasional (9.1.2)", "PT KAI (tabel 73)", satuan="Ribu Ton", **NAS)
add("kereta_api_nasional", 2051, "Jumlah penumpang kereta api menurut moda/wilayah (Jabodetabek, non-Jabodetabek, Whoosh), nasional (9.1.2)", "PT KAI dan KCI (tabel 2051)", satuan="Orang", **NAS)
add("kereta_api_nasional", 1195, "Panjang jaringan jalan rel kereta api, nasional (9.1.1, pendukung)", "Kemenhub (tabel 1195)", satuan="km", **NAS)
add("kendaraan_bermotor_nasional", 57, "Jumlah kendaraan bermotor menurut jenis, nasional (pendukung 9.1, 11.2)", "Polri (tabel 57)", satuan="Unit", **NAS)
# ------------------------------------------------------------------ TUJUAN 10
add("ipm_kabkota", 413, "Indeks Pembangunan Manusia (IPM) metode baru, kab/kota (dasar tujuan 10; juga 1, 3, 4, 8)", "IPM metode baru (tabel 413)", satuan="Indeks", catatan="UHH versi proyeksi lama. " + KK)
add("ipm_kabkota", 2205, "IPM metode baru dengan UHH hasil Long Form SP2020, kab/kota", "IPM metode baru, UHH SP2020 LF (tabel 2205)", satuan="Indeks",
    catatan="Seri revisi; tumpang tindih tahun dengan var 413 tetapi angka berbeda, jangan digabung. " + KK)
add("ipm_kabkota", 7, "IPM metode lama (1996-2013), kab/kota", "IPM metode lama (tabel 7)", satuan="Indeks", catatan="Metode lama; tidak sebanding dengan metode baru (var 413). " + KK)
add("ipm_provinsi", 494, "IPM metode baru menurut provinsi", "IPM metode baru (tabel 494)", satuan="Indeks", catatan=PV)
add("ipm_provinsi", 2207, "IPM metode baru menurut provinsi, UHH hasil Long Form SP2020", "IPM metode baru, UHH SP2020 LF (tabel 2207)", satuan="Indeks", catatan="Seri revisi; jangan digabung dengan var 494.")
add("ipm_provinsi", 202, "IPM metode lama menurut provinsi (1996-2013)", "IPM metode lama (tabel 202)", satuan="Indeks", catatan="Metode lama; tidak sebanding dengan var 494.")
add("ipm_komponen_kabkota", 414, "Umur harapan hidup saat lahir (UHH) metode baru, kab/kota (komponen IPM)", "IPM metode baru (tabel 414)", satuan="Tahun",
    catatan="Angka primer komponen. RLS (var 415) dan HLS (var 417) sudah ada di rls_kabkota.csv dan hls_kabkota.csv. " + KK)
add("ipm_komponen_kabkota", 416, "Pengeluaran per kapita disesuaikan metode baru, kab/kota (komponen IPM)", "IPM metode baru (tabel 416)", satuan="Ribu Rupiah/Orang/Tahun", catatan="Angka primer komponen.")
add("ipm_komponen_kabkota", 3, "Angka harapan hidup metode lama, kab/kota (1996-2013)", "IPM metode lama (tabel 3)", satuan="Tahun", catatan="Metode lama; jangan digabung dengan var 414.")
add("ipm_komponen_kabkota", 6, "Pengeluaran per kapita disesuaikan metode lama, kab/kota (1996-2013)", "IPM metode lama (tabel 6)", satuan="Ribu Rupiah", catatan="Metode lama; jangan digabung dengan var 416.")
add("miskin_kab_tertinggal", 2664, "Persentase penduduk miskin di kabupaten daerah tertinggal (10.1.1.f)", "Susenas (tabel 2664)", persen=True, satuan="Persen",
    catatan="Hanya sekitar 62 kabupaten daerah tertinggal (bukan seluruh kab/kota). Daftar kabupaten dari API, tidak diverifikasi ke Perpres daerah tertinggal.")
# ------------------------------------------------------------------ TUJUAN 11
add("hunian_layak_provinsi", 1241, "Persentase rumah tangga yang memiliki akses terhadap hunian layak menurut provinsi (11.1.1.a)", "Susenas (tabel 1241)", persen=True, satuan="Persen", catatan="Pasangan provinsi dari hunian_layak_kabkota.csv (var 2699, mulai 2020). Catatan BPS: sejak 2019 hunian layak = 4 kriteria (luas >= 7,2 m2/kapita, air minum layak, sanitasi layak, ketahanan bangunan); sebelum 2019 kriteria berbeda, jadi ada patahan seri di 2019. " + PV)
add("hunian_layak_nasional", 1242, "Persentase rumah tangga dengan akses hunian layak menurut klasifikasi desa/kota, nasional (11.1.1.a)", "Susenas (tabel 1242)", persen=True, satuan="Persen", **NAS)
add("luas_lantai_layak_kabkota", 2831, "Persentase rumah tangga dengan luas lantai >= 7,2 m2 per kapita menurut kab/kota (11.1.1, komponen hunian layak)", "Susenas (tabel 2831)", persen=True, satuan="Persen",
    catatan="Satu komponen hunian layak (kecukupan luas); kab/kota 514. Catatan API menyebut indikator '< 7,2 m2' tetapi judul dan nilai (rata-rata 94 persen) menunjukkan >= 7,2 m2.")
add("kepemilikan_rumah_provinsi", 849, "Persentase rumah tangga menurut status kepemilikan bangunan tempat tinggal milik sendiri, provinsi (11.1, pendukung)", "Susenas (tabel 849)", persen=True, satuan="Persen", catatan=PV)
add("kepemilikan_rumah_provinsi", 836, "Persentase rumah tangga milik sendiri menurut provinsi dan klasifikasi desa/kota (11.1, pendukung)", "Susenas (tabel 836)", persen=True, satuan="Persen", catatan="Rincian = Perkotaan/Perdesaan/Perkotaan+Perdesaan.")
add("kepemilikan_rumah_provinsi", 850, "Persentase rumah tangga menurut status kontrak/sewa, provinsi (11.1, pendukung)", "Susenas (tabel 850)", persen=True, satuan="Persen")
add("kumuh_perkotaan_provinsi", 1561, "Persentase rumah tangga kumuh perkotaan (40% terbawah) menurut provinsi (11.1.1)", "Susenas (tabel 1561)", persen=True, satuan="Persen",
    catatan="Rumah tangga kumuh menurut definisi BPS (tidak punya air minum layak, sanitasi layak, luas >= 7,2 m2/kapita, atau bangunan layak) untuk rumah tangga perkotaan kelompok pengeluaran 40% terbawah, bukan semua rumah tangga. " + PV)
add("permukiman_desa_provinsi", 1109, "Desa/kelurahan menurut keberadaan permukiman kumuh, provinsi (11.1.1, pendukung)", PODES + ", tabel 1109", satuan="Desa", catatan=PV + " Rincian = Ada / Tidak Ada / Jumlah.")
add("permukiman_desa_provinsi", 1105, "Desa/kelurahan menurut keberadaan permukiman di bantaran sungai, provinsi (11.1, 11.5 pendukung)", PODES + ", tabel 1105", satuan="Desa")
add("bencana_desa_provinsi", 954, "Desa/kelurahan menurut jenis bencana alam dalam tiga tahun terakhir, provinsi (11.5, 13.1)", PODES + ", tabel 954", satuan="Desa", catatan=PV + " Rincian = jenis bencana. Sebagai pengganti BNPB DIBI (kab/kota) yang tidak dapat diambil.")
add("bencana_desa_provinsi", 171, "Jumlah desa/kelurahan yang mengalami bencana alam menurut provinsi dan jenis (banjir, gempa, longsor) (11.5)", PODES + ", tabel 171", satuan="Desa", catatan="Satuan tidak tertulis di API (Desa).")
add("korban_bencana_nasional", 1804, "Jumlah korban meninggal, hilang, terluka, menderita dan mengungsi akibat bencana, nasional (11.5.1)", "BNPB (tabel 1804)", satuan="Orang", **NAS)
add("korban_bencana_nasional", 1246, "Korban bencana per 100.000 orang, nasional (11.5.1)", "BNPB (tabel 1246)", satuan="Per 100.000 penduduk", **NAS, catatan="Satuan tidak tertulis di API; judul tabel 'per 100.000 orang'.")
add("angkutan_ke_tempat_kerja_nasional", 1244, "Persentase rumah tangga menurut angkutan utama menuju tempat bekerja dan sekolah, nasional (11.2, pendukung)", "Indikator Perilaku Peduli Lingkungan Hidup 2014, BPS (tabel 1244)", persen=True, satuan="Persen", **NAS,
    catatan="Hanya tahun 2014 (satu tahun). Bukan indikator 11.2.1 (akses angkutan umum).")
add("iklh_provinsi", 2531, "Indeks Kualitas Lingkungan Hidup (IKLH) menurut provinsi (11.6.2, 12, 13, 15 pendukung)", "Kementerian Lingkungan Hidup melalui BPS (tabel 2531)", satuan="Indeks", catatan=PV)
add("iklh_provinsi", 2532, "Komponen IKLH menurut provinsi: kualitas udara, air, tutupan lahan, lahan, ekosistem gambut, air laut", "Kementerian Lingkungan Hidup melalui BPS (tabel 2532)", satuan="Indeks",
    catatan="Rincian = komponen. Indeks Kualitas Udara (IKU) dan Air (IKA) = sumber KLH, sehingga tidak perlu diambil dari situs KLH. Komponen tidak ada di semua provinsi/tahun (gambut, air laut).")
add("pencemaran_desa_provinsi", 959, "Desa/kelurahan menurut jenis pencemaran lingkungan hidup (air, tanah, udara), provinsi (11.6, 12 pendukung)", PODES + ", tabel 959", satuan="Desa", catatan=PV)
# ------------------------------------------------------------------ TUJUAN 12
add("limbah_nasional", 1281, "Proporsi limbah B3 yang dikelola/diolah sesuai peraturan, nasional (12.4.2)", "Kementerian LHK melalui BPS (tabel 1281)", persen=True, satuan="Persen", **NAS, catatan="Hanya 2015-2017. Rincian = Dikelola / Tidak Dikelola.")
add("limbah_nasional", 1279, "Persentase limbah cair industri yang diolah secara aman, nasional (12.4.2, 6.3.1)", "Kementerian LHK melalui BPS (tabel 1279)", persen=True, satuan="Persen", **NAS)
KODES = list(dict.fromkeys(c["kode"] for c in D))
RENT = {2205: (0, 100), 413: (0, 100), 7: (0, 100), 494: (0, 100), 2207: (0, 100), 202: (0, 100), 414: (30, 95), 416: (0, 3e5), 3: (30, 95), 6: (0, 3e5),
        1214: (0, 100), 1198: (0, 100), 2531: (0, 100), 2532: (0, 100)}
DUGAAN_SAMA = {"sampah_sipsn_kabkota"}  # berkas non-BPS dari fungsi sipsn()


def _manifes():
    return json.load(open(MANIFES)) if os.path.exists(MANIFES) else []


def _boleh_tulis(kode):
    p = os.path.join(B.DATA, f"{kode}.csv")
    return (not os.path.exists(p)) or kode in _manifes()


def _catat(kode):
    m = _manifes()
    if kode not in m: m.append(kode)
    json.dump(m, open(MANIFES, "w"))


def _tulis_katalog(baris):
    ada = {}
    if os.path.exists(KAT_OUT):
        for r in list(csv.reader(open(KAT_OUT, encoding="utf-8")))[1:]: ada[(r[0], r[2])] = r
    for r in baris: ada[(r[0], str(r[2]))] = [str(x) for x in r]
    with open(KAT_OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(B.KATCOLS); w.writerows(ada.values())


def ambil(pilih=()):
    B.KEY = B._key()
    if not B.KEY: sys.exit("Set BPS_API_KEY_FILE")
    os.makedirs(RAW9, exist_ok=True)
    hari = date.today().isoformat(); diagall = {}
    for kode in KODES:
        if pilih and kode not in pilih: continue
        if not _boleh_tulis(kode): print("lewati (berkas sudah ada, bukan buatan skrip ini)", kode); continue
        rows_k = []; kat_k = []
        for cfg in [c for c in D if c["kode"] == kode]:
            rows, diag = B.ambil_cfg(cfg)
            diagall[f"{kode}:{cfg['var']}"] = diag
            if rows is None: print("GAGAL", kode, cfg["var"]); continue
            ths = sorted({r[4] for r in rows})
            catat = [cfg.get("catatan", "")]
            if diag["kosong"]: catat.append("Tahun terdaftar tanpa data: " + ",".join(diag["kosong"]))
            if diag["gagal"]: catat.append("Tahun gagal diunduh: " + ",".join(diag["gagal"]))
            if diag["tidak_cocok"]: catat.append(f"{len(diag['tidak_cocok'])} berkas-tahun: kunci cocok != isi datacontent")
            if diag["bukan_angka"]: catat.append(f"{diag['bukan_angka']} nilai bukan angka dilewati")
            kat_k.append([kode, cfg["nama"], cfg["var"], diag["judul"], cfg.get("satuan") or diag["satuan"],
                          "+".join(sorted({r[2] for r in rows})), ths[0] if ths else "", ths[-1] if ths else "", len(rows),
                          "; ".join(sorted({r[7] for r in rows})), " ".join(c for c in catat if c),
                          f"{B.BASE}list/model/data/lang/ind/domain/0000/var/{cfg['var']}/th/{{th_id}}", hari])
            rows_k += rows
            print(f"{kode} var {cfg['var']}: {len(rows)} nilai, {ths[0] if ths else '-'}-{ths[-1] if ths else '-'}"
                  f"{' kosong=' + str(diag['kosong']) if diag['kosong'] else ''}{' gagal=' + str(diag['gagal']) if diag['gagal'] else ''}", flush=True)
        if rows_k:
            rows_k.sort(key=lambda r: (r[8], r[7], r[0], r[3], r[4], r[5]))
            with open(os.path.join(B.DATA, f"{kode}.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f); w.writerow(B.COLS); w.writerows(rows_k)
            _catat(kode); _tulis_katalog(kat_k)
    json.dump(diagall, open(os.path.join(RAW9, "diagnostik_tujuan9_12.json"), "w"), ensure_ascii=False)
    if B.GAGAL: print("Permintaan gagal:", [g[0] for g in B.GAGAL])


# ------------------------------------------------------------------ SIPSN (non-BPS)
# nama SIPSN -> kode BPS untuk ejaan yang berbeda (dicek manual terhadap kode di penduduk_kabkota.csv)
ALIAS = {"kota makassar": "7371", "kota banjarbaru": "6372", "kabupaten banyuasin": "1607", "kabupaten tulang bawang": "1808",
         "kabupaten pangkajene kepulauan": "7309", "kabupaten kota baru": "6302", "kabupaten toba samosir": "1206", "kabupaten pasangkayu": "7605",
         "kabupaten tanimbar": "8101", "kabupaten kepulauan seribu": "3101", "kabupaten mahakam hulu": "6411"}
def _norm(s): return re.sub(r"\s+", " ", s).strip().lower()


def _angka_id(x):
    """'2.784 tpd' -> 2784 ; '22,10' -> 22.10 ; '54.15' -> 54.15 (titik desimal pada kolom Nilai Kinerja); '-' -> None."""
    x = x.replace("tpd", "").strip()
    if x in ("", "-"): return None
    if "," in x: x = x.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", x): x = x.replace(".", "")
    return float(x)


def sipsn():
    """Beranda SIPSN (sampahnasional.kemenlh.go.id, robots.txt: Disallow kosong, tanpa login) memuat satu tabel per kab/kota (snapshot).
    Berkas HTML sudah diunduh satu kali (data/raw/tujuan9_12/sipsn/); fungsi ini hanya membaca."""
    kode = "sampah_sipsn_kabkota"
    if not _boleh_tulis(kode): sys.exit("berkas sudah ada, bukan buatan skrip ini")
    s = open(SIPSN_HTML, encoding="utf-8", errors="ignore").read()
    i = s.find('id="detailTable"'); t = s[i:s.find("</table>", i)]
    cell = lambda r: [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
    R = [c for c in (cell(r) for r in re.findall(r"<tr>(.*?)</tr>", t, re.S)) if len(c) == 20]
    # peta nama -> kode BPS dari penduduk_kabkota.csv (pakai kode yang punya tahun paling baru bila ada ganda)
    kab = {}
    for r in B.baca("penduduk_kabkota"):
        if r["tingkat"] != "kabkota": continue
        kab.setdefault(_norm(r["wilayah"]), {})[r["kode_wilayah"]] = max(int(r["tahun"]), kab.get(_norm(r["wilayah"]), {}).get(r["kode_wilayah"], 0))
    prov = {r["kode_wilayah"]: r["wilayah"] for r in B.baca("penduduk_provinsi") if r["tingkat"] == "provinsi"}
    rows = []; tak = []; seen = set()
    ukuran = [(17, "Timbulan sampah (ton/hari)", "Ton/Hari"), (18, "Sampah terkelola (%)", "Persen"), (19, "Sampah belum terkelola (%)", "Persen"),
              (6, "Bank sampah unit (BSU) aktif", "Unit"), (7, "Bank sampah unit (BSU) tidak aktif", "Unit"),
              (9, "Bank sampah induk (BSI) aktif", "Unit"), (10, "Bank sampah induk (BSI) tidak aktif", "Unit")]
    for r in R:
        nm = r[2]
        if not nm: continue
        n = re.sub(r"^kabupaten\s+", "", _norm(nm))
        cand = kab.get(n) or kab.get(_norm(nm))
        if not cand and _norm(nm) not in ALIAS: tak.append(nm); continue
        kd = ALIAS.get(_norm(nm)) or max(cand, key=cand.get)
        if kd in seen: tak.append("GANDA " + nm); continue
        seen.add(kd)
        kosong = (_angka_id(r[17]) or 0) == 0  # timbulan 0 = belum diisi pemda; persen terkelola 0/100 pada baris itu adalah isian bawaan
        for idx, rinc, _ in ukuran:
            v = _angka_id(r[idx])
            if v is None or (kosong and idx in (17, 18, 19) and (idx == 17 or r[18] in ("0,00", "-"))): continue
            rows.append([kd, nm, "kabkota", rinc, 2026, "Snapshot 2026-12-19", format(v, "g"), "SIPSN KLH, beranda sampahnasional.kemenlh.go.id", "sipsn"])
    rows.sort(key=lambda r: (r[3], r[0]))
    with open(os.path.join(B.DATA, f"{kode}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(B.COLS); w.writerows(rows)
    _catat(kode)
    _tulis_katalog([[kode, "Timbulan dan pengelolaan sampah per kab/kota dari beranda SIPSN (11.6.1, 12.4.2, 12.5.1; non-BPS)", "sipsn",
                     "SIPSN KLH - tabel kinerja pengelolaan sampah kab/kota", "Ton/Hari; Persen; Unit", "kabkota", 2026, 2026, len(rows),
                     "SIPSN KLH, beranda (label 'Data Terverifikasi Update 2026')",
                     "Satu snapshot (diunduh 2026-12-19); tahun data sebenarnya tidak dinyatakan situs, tahun=2026 adalah tahun pembaruan situs. "
                     "Isian kab/kota dilaporkan pemda sendiri; sebagian kab/kota timbulan 0 atau kosong (dibuang). Hanya kab/kota yang namanya cocok dengan penduduk_kabkota.csv. "
                     f"Tidak cocok/ganda: {len(tak)}. Rincian 'Sampah terkelola (%)' dan 'belum terkelola' = persen dari timbulan menurut SIPSN.",
                     "https://sampahnasional.kemenlh.go.id/", date.today().isoformat()]])
    print(f"{kode}: {len(rows)} nilai, {len(seen)} kab/kota cocok, tidak cocok/ganda {len(tak)}: {tak[:15]}")


# ------------------------------------------------------------------ cek
def cek():
    UN = [r for r in csv.DictReader(open(os.path.join(B.DATA, "sdg_nasional_un.csv"), encoding="utf-8")) if r["indikator"].split(".")[0] in ("9", "10", "11", "12")]
    ADA = [k for k in KODES if os.path.exists(os.path.join(B.DATA, f"{k}.csv"))] + (["sampah_sipsn_kabkota"] if os.path.exists(os.path.join(B.DATA, "sampah_sipsn_kabkota.csv")) else [])
    print("== 1. duplikat, angka, rentang")
    tot = 0
    for kode in ADA:
        R = B.baca(kode); tot += len(R)
        ks = [(r["kode_wilayah"], r["rincian"], r["tahun"], r["periode"], r["seri"], r["var_id"]) for r in R]
        assert len(ks) == len(set(ks)), f"duplikat di {kode}"
        for r in R:
            x = float(r["nilai"]); assert x == x and abs(x) < 1e18, (kode, r)
            cs = [c for c in D if c["kode"] == kode and str(c["var"]) == r["var_id"]]
            if cs and cs[0].get("persen"): assert 0 <= x <= 100, (kode, r)
            if cs and cs[0]["var"] in RENT: assert RENT[cs[0]["var"]][0] <= x <= RENT[cs[0]["var"]][1], (kode, r)
            if x < 0: raise AssertionError(("negatif", kode, r))
        nol = defaultdict(int)
        for r in R:
            if float(r["nilai"]) == 0: nol[r["var_id"]] += 1
        print(f"OK {kode}: {len(R)} baris" + (f"; nilai 0 per var (tidak dikoreksi): {dict(nol)}" if nol else ""))
    print(f"total {tot} baris di {len(ADA)} berkas, tanpa duplikat, semua numerik dan tidak negatif, persen 0-100, indeks dalam rentang")
    print("== 2. jumlah wilayah per tahun (var tingkat: tahun:jumlah)")
    for kode in ADA:
        per = defaultdict(lambda: defaultdict(set))
        for r in B.baca(kode): per[(r["var_id"], r["tingkat"])][int(r["tahun"])].add(r["kode_wilayah"])
        for (v, tk), by in sorted(per.items()):
            if tk != "nasional": print(f"{kode} var{v} {tk}: ", " ".join(f"{y}:{len(s)}" for y, s in sorted(by.items())))
    print("== 3. konsistensi internal")
    def val(kode, var, rinc=None, th=None, wil=None):
        return {(r["kode_wilayah"], r["rincian"], int(r["tahun"])): float(r["nilai"]) for r in B.baca(kode) if r["var_id"] == str(var)
                and (rinc is None or r["rincian"] == rinc) and (th is None or int(r["tahun"]) == th) and (wil is None or r["kode_wilayah"] == wil)}
    # jalan: kewenangan jumlah = jenis permukaan jumlah
    J50 = val("jalan_nasional", 50, "Jumlah"); J51 = val("jalan_nasional", 51, "Jumlah")
    sel = [(abs(J50[k] - J51[k]), k[2]) for k in J50 if k in J51]
    print(f"Panjang jalan: jumlah menurut kewenangan (50) vs menurut permukaan (51): {len(sel)} tahun sama, selisih maks {max(sel)[0]:.0f} km (tahun {max(sel)[1]})")
    print("  total jalan (km) 2022/2023/2024:", [J50.get(("9999", "Jumlah", y)) for y in (2022, 2023, 2024)])
    # IMK: jumlah provinsi = nasional
    for var in (440, 441, 444):
        V = defaultdict(float); N = {}
        for r in B.baca("industri_mikro_kecil_provinsi"):
            if r["var_id"] != str(var): continue
            k = (r["tahun"], r["rincian"])
            if r["tingkat"] == "provinsi": V[k] += float(r["nilai"])
            else: N[k] = float(r["nilai"])
        d = [abs(V[k] - N[k]) / N[k] for k in N if k in V and N[k]]
        print(f"IMK var {var}: jumlah provinsi vs baris INDONESIA: {len(d)} pasangan, selisih relatif maks {max(d):.4f}, median {sorted(d)[len(d)//2]:.4f}")
    # PODES: Ada + Tidak Ada = Jumlah
    for var in (1109,):
        V = defaultdict(dict)
        for r in B.baca("permukiman_desa_provinsi"):
            if r["var_id"] == str(var): V[(r["kode_wilayah"], r["tahun"])][r["rincian"]] = float(r["nilai"])
        bad = [(k, v) for k, v in V.items() if abs(v.get("Ada", 0) + v.get("Tidak Ada", 0) - v.get("Jumlah", 0)) > 0.5]
        print(f"PODES kumuh (1109): Ada + Tidak Ada = Jumlah di {len(V) - len(bad)} dari {len(V)} (provinsi, tahun); kasus tidak sama: {bad[:3]}")
    # 1686 BTS: kuat+lemah+tidak = 1677 total BTS
    A = val("sinyal_bts_desa_provinsi", 1677, "Perkotaan+Perdesaan"); S = defaultdict(float)
    for r in B.baca("sinyal_bts_desa_provinsi"):
        if r["var_id"] == "1686": S[(r["kode_wilayah"], r["rincian"] if False else "Perkotaan+Perdesaan", int(r["tahun"]))] += float(r["nilai"])
    d = [abs(A[k] - S[k]) for k in A if k in S]
    print(f"BTS: jumlah menurut sinyal (1686) vs jumlah BTS (1677): {len(d)} pasangan, selisih maks {max(d) if d else 'n/a'}")
    # IPM kab/kota: provinsi dan nasional ada; IPM nasional vs angka resmi BPS
    print("== 4. banding nasional dengan seri UN (sdg_nasional_un.csv) dan angka resmi BPS")
    def un(kd, th, kunci=""):
        return [(r["rincian"][:50], r["nilai"]) for r in UN if r["seri_kode"] == kd and r["tahun"] == str(th) and kunci in r["rincian"]]
    IP = {r["tahun"]: r["nilai"] for r in B.baca("ipm_provinsi") if r["var_id"] == "494" and r["tingkat"] == "nasional"}
    IK = {r["tahun"]: r["nilai"] for r in B.baca("ipm_kabkota") if r["var_id"] == "413" and r["tingkat"] == "nasional"}
    print("IPM nasional metode baru (494):", {y: IP.get(y) for y in ("2020", "2021", "2022", "2023", "2024")}, "| dari ipm_kabkota (413):", {y: IK.get(y) for y in ("2022", "2023", "2024")},
          "| angka resmi BPS (rilis): 2022 73,77; 2023 74,39; 2024 75,02")
    L = {r["tahun"]: r["nilai"] for r in B.baca("ipm_provinsi") if r["var_id"] == "2207" and r["tingkat"] == "nasional"}
    print("IPM nasional UHH SP2020 LF (2207):", {y: L.get(y) for y in ("2020", "2022", "2023", "2024", "2025")})
    M = defaultdict(float); NM = {}
    for r in B.baca("industri_mikro_kecil_provinsi"):
        if r["var_id"] == "440" and r["tingkat"] == "nasional" and r["rincian"] in ("Mikro", "Kecil"): NM[r["tahun"], r["rincian"]] = r["nilai"]
    print("Perusahaan IMK nasional 2022, 2023, 2024 (Mikro/Kecil):", {k: v for k, v in NM.items() if k[0] in ("2022", "2023", "2024")})
    ibs = val("industri_besar_sedang_nasional", 200, "JUMLAH")
    print("Perusahaan IBS 2023 (200):", ibs.get(("9999", "JUMLAH", 2023)), "| BPS rilis IBS 2022 ~ 30 ribu perusahaan (angka kira-kira, belum diverifikasi)")
    man = val("manufaktur_provinsi", 2755, wil=None)
    print("Tenaga kerja manufaktur nasional % (2755):", {k[2]: v for k, v in man.items() if k[0] == "9999" or k[0].startswith("99") and k[1] == ""}, "| UN SL_TLF_MANF 2022/2023:", un("SL_TLF_MANF", 2022), un("SL_TLF_MANF", 2023))
    # sinyal: persen desa dengan BTS vs UN cakupan jaringan (konsep berbeda)
    desa = val("sinyal_bts_desa_provinsi", 1676, "Perkotaan+Perdesaan", 2021); lem = val("sinyal_bts_desa_provinsi", 1675, "Perkotaan+Perdesaan", 2021)
    bts = val("sinyal_bts_desa_provinsi", 1677, "Perkotaan+Perdesaan", 2021)
    nas = [k for k in desa if k[0] == "9999" or k[0] == "99"]
    print("Desa sinyal kuat / lemah / BTS nasional 2021:", [(v.get((k[0], k[1], 2021))) for v in (desa, lem, bts) for k in nas[:1]], "| UN IT_MOB_4GNTWK 2021 (penduduk terjangkau 4G, konsep beda):", un("IT_MOB_4GNTWK", 2021), "; 3G:", un("IT_MOB_3GNTWK", 2021))
    # kumuh perkotaan 40% terbawah vs UN slum
    ku = {r["tahun"]: r["nilai"] for r in B.baca("kumuh_perkotaan_provinsi") if r["tingkat"] == "nasional"}
    print("Rumah tangga kumuh perkotaan 40% terbawah, nasional (1561):", ku, "| UN EN_LND_SLUM:", [(r["tahun"], r["nilai"]) for r in UN if r["seri_kode"] == "EN_LND_SLUM" and 2015 <= int(r["tahun"]) <= 2019])
    # hunian layak provinsi vs kab/kota (2020-2025) nasional
    hn = {r["tahun"]: r["nilai"] for r in B.baca("hunian_layak_provinsi") if r["tingkat"] == "nasional"}
    hk = {}
    for r in B.baca("hunian_layak_kabkota"):
        if r["tingkat"] == "kabkota": hk.setdefault(r["tahun"], []).append(float(r["nilai"]))
    hk = {y: round(sum(v) / len(v), 2) for y, v in hk.items()}
    print("Hunian layak nasional 2020-2025: tabel provinsi 1241", {y: hn.get(y) for y in map(str, range(2020, 2026))}, "| rata-rata sederhana kab/kota 2699 (tanpa bobot, bukan angka nasional)", {y: hk.get(y) for y in map(str, range(2020, 2026))})
    # IKLH
    ik = {r["tahun"]: r["nilai"] for r in B.baca("iklh_provinsi") if r["var_id"] == "2531" and r["tingkat"] == "nasional"}
    print("IKLH nasional (2531):", ik, "| angka resmi KLH: 2022 72,42; 2023 72,54 (ingatan, belum diverifikasi ke dokumen KLH)")
    # bencana: korban UN vs BPS
    kb = {(r["rincian"], r["tahun"]): r["nilai"] for r in B.baca("korban_bencana_nasional") if r["var_id"] == "1804"}
    print("Korban bencana BPS 1804 (2018, 2019):", {k: v for k, v in kb.items() if k[1] in ("2018", "2019")}, "| UN VC_DSR_MORT 2018:", un("VC_DSR_MORT", 2018), "VC_DSR_AFFCT 2018:", un("VC_DSR_AFFCT", 2018))
    # SIPSN
    if "sampah_sipsn_kabkota" in ADA:
        S = B.baca("sampah_sipsn_kabkota")
        tim = [float(r["nilai"]) for r in S if r["rincian"] == "Timbulan sampah (ton/hari)"]
        ter = [(float(r["nilai"]), r["kode_wilayah"]) for r in S if r["rincian"] == "Sampah terkelola (%)"]
        print(f"SIPSN: {len(tim)} kab/kota dengan timbulan; jumlah {sum(tim):,.0f} ton/hari (kartu ringkasan beranda: 144.157 tpd) = {sum(tim)*365/1e6:.1f} juta ton/tahun; "
              f"UN EN_MWT_COLLV 2017: {un('EN_MWT_COLLV', 2017)}; persen terkelola min {min(ter)[0]}, maks {max(ter)[0]}")
        print("  jumlah kab/kota dengan baris:", len({r['kode_wilayah'] for r in S}), "dari 514 kab/kota")


if __name__ == "__main__":
    a = sys.argv[1]
    {"ambil": lambda: ambil(sys.argv[2:]), "sipsn": sipsn, "cek": cek}[a]()
