#!/usr/bin/env python3
"""SDG tujuan 4 (pendidikan) dari BPS WebAPI. Memakai fungsi ambil_bps.py (tidak menulis ulang).
  BPS_API_KEY_FILE=/path/key python3 ambil_bps_tujuan4.py ambil   # tulis data/<kode>.csv dan TAMBAH baris ke data/katalog.csv
  python3 ambil_bps_tujuan4.py cek                                 # assert + ringkasan
Katalog hanya ditambah (kode yang sudah ada dilewati); diagnostik.json dan berkas lain tidak disentuh."""
import csv, glob, json, os, sys
from collections import defaultdict
from datetime import date
import ambil_bps as B

NAS = dict(wil="nasional")  # tabel hanya nasional: sumbu vervar (kuintil, jenis kelamin, ...) masuk ke rincian
D = []
def add(kode, var, nama, seri, **kw): D.append(dict(kode=kode, var=var, nama=nama, seri=seri, **kw))

P = "Papua dipecah: 34 provinsi sampai 2023, 38 mulai 2024 (lihat jumlah wilayah per tahun)."
# --- 4.1.2 tingkat penyelesaian
add("penyelesaian_pendidikan_provinsi", 1980, "Tingkat penyelesaian pendidikan SD/SMP/SMA menurut provinsi (SDGs 4.1.2)", "Susenas KOR (tabel 1980)", persen=True, satuan="Persen", catatan=P)
add("penyelesaian_pendidikan_nasional", 1981, "Tingkat penyelesaian pendidikan menurut daerah (kota/desa), nasional (4.1.2)", "Susenas KOR (tabel 1981)", persen=True, satuan="Persen", **NAS)
add("penyelesaian_pendidikan_nasional", 1982, "Tingkat penyelesaian pendidikan menurut jenis kelamin, nasional (4.1.2)", "Susenas KOR (tabel 1982)", persen=True, satuan="Persen", **NAS)
add("penyelesaian_pendidikan_nasional", 1983, "Tingkat penyelesaian pendidikan menurut kuintil pengeluaran, nasional (4.1.2)", "Susenas KOR (tabel 1983)", persen=True, satuan="Persen", **NAS)
add("penyelesaian_pendidikan_nasional", 2645, "Tingkat penyelesaian pendidikan menurut status disabilitas, nasional (4.1.2*)", "BPS SDGs 2025 (tabel 2645)", persen=True, satuan="Persen", **NAS)
add("penyelesaian_pendidikan_nasional", 2693, "Tingkat penyelesaian pendidikan menurut kelompok pengeluaran, nasional (4.1.2*)", "BPS SDGs 2025 (tabel 2693)", persen=True, satuan="Persen", **NAS)
# --- 4.2.2 pembelajaran terorganisir setahun sebelum SD, dan APK PAUD (indikator berbeda)
add("paud_setahun_provinsi", 1990, "Tingkat partisipasi pembelajaran terorganisir satu tahun sebelum usia SD, provinsi (SDGs 4.2.2)", "Susenas KOR (tabel 1990)", persen=True, satuan="Persen", catatan=P)
add("paud_setahun_nasional", 1992, "Partisipasi satu tahun sebelum SD menurut daerah, nasional (4.2.2)", "Susenas KOR (tabel 1992)", persen=True, satuan="Persen", **NAS)
add("paud_setahun_nasional", 1994, "Partisipasi satu tahun sebelum SD menurut jenis kelamin, nasional (4.2.2)", "Susenas KOR (tabel 1994)", persen=True, satuan="Persen", **NAS)
add("paud_setahun_nasional", 2682, "Partisipasi satu tahun sebelum SD menurut kuintil, nasional (4.2.2*)", "BPS SDGs 2025 (tabel 2682)", persen=True, satuan="Persen", **NAS)
add("paud_setahun_nasional", 2683, "Partisipasi satu tahun sebelum SD menurut kelompok pengeluaran, nasional (4.2.2*)", "BPS SDGs 2025 (tabel 2683)", persen=True, satuan="Persen", **NAS)
add("paud_setahun_nasional", 2684, "Partisipasi satu tahun sebelum SD menurut status disabilitas, nasional (4.2.2*)", "BPS SDGs 2025 (tabel 2684)", persen=True, satuan="Persen", **NAS)
add("apk_paud_provinsi", 1439, "APK PAUD (usia 3-6 tahun) menurut provinsi", "Susenas (tabel 1439)", persen=False, satuan="Persen",
    catatan="Bukan indikator 4.2.2 (APK 3-6 tahun, TK/RA/BA/PaudQu/SPS); APK bisa melebihi 100. " + P)
# --- 4.3.1 partisipasi remaja dan dewasa
add("pelatihan_dewasa_provinsi", 2685, "Partisipasi remaja dan dewasa dalam pendidikan dan pelatihan 12 bulan terakhir menurut provinsi dan umur (SDGs 4.3.1*)", "BPS SDGs 2025 (tabel 2685)", persen=True, satuan="Persen", catatan=P)
# --- 4.4.1 TIK
add("tik_provinsi", 1451, "Remaja/dewasa 15-24 tahun dengan keterampilan TIK, provinsi (SDGs 4.4.1.a)", "Susenas KOR (tabel 1451)", persen=True, satuan="Persen", catatan=P)
add("tik_provinsi", 1447, "Remaja/dewasa 15-59 tahun dengan keterampilan TIK, provinsi (SDGs 4.4.1.b)", "Susenas KOR (tabel 1447)", persen=True, satuan="Persen")
for v, n in ((1452, "15-24 menurut kuintil"), (1453, "15-24 menurut daerah"), (1454, "15-24 menurut jenis kelamin"), (2689, "15-24 menurut kelompok pengeluaran"),
             (2690, "15-24 menurut disabilitas"), (1448, "15-59 menurut kuintil"), (1449, "15-59 menurut daerah"), (1450, "15-59 menurut jenis kelamin"),
             (2635, "15-59 menurut kelompok pengeluaran"), (2615, "15-59 menurut disabilitas")):
    add("tik_nasional", v, f"Keterampilan TIK remaja/dewasa {n}, nasional (4.4.1)", f"BPS (tabel {v})", persen=True, satuan="Persen", **NAS)
# --- 4.6.1 melek aksara / huruf
add("melek_aksara_provinsi", 1458, "Angka melek aksara 15 tahun ke atas, provinsi", "Susenas Maret (tabel 1458)", persen=True, satuan="Persen", catatan=P)
add("melek_aksara_provinsi", 1462, "Angka melek aksara 15-24 tahun, provinsi", "Susenas Maret (tabel 1462)", persen=True, satuan="Persen")
add("melek_aksara_provinsi", 1466, "Angka melek aksara 15-59 tahun, provinsi", "Susenas Maret (tabel 1466)", persen=True, satuan="Persen")
add("buta_aksara_provinsi", 102, "Angka buta aksara menurut provinsi dan kelompok umur (15+, 15-44, 45+)", "Susenas (tabel 102)", persen=True, satuan="Persen", catatan=P)
add("melek_aksara_nasional", 2694, "Angka melek aksara 15+ menurut kelompok umur, nasional (SDGs 4.6.1.a)", "BPS SDGs 2025 (tabel 2694)", persen=True, satuan="Persen", **NAS)
add("melek_aksara_nasional", 2695, "Angka melek aksara 15+ menurut kelompok pengeluaran, nasional (4.6.1.a)", "BPS SDGs 2025 (tabel 2695)", persen=True, satuan="Persen", **NAS)
add("melek_aksara_nasional", 2696, "Angka melek aksara 15+ menurut status disabilitas, nasional (4.6.1.a)", "BPS SDGs 2025 (tabel 2696)", persen=True, satuan="Persen", **NAS)
add("melek_huruf_kabkota", 4, "Angka melek huruf menurut kab/kota (komponen IPM metode lama)", "IPM metode lama (tabel 4)", persen=True, satuan="Persen",
    catatan="Metode IPM lama, hanya sampai 2013; tidak sebanding dengan angka melek aksara Susenas 2015+. Kode wilayah struktur lama (Papua dll).")
# --- RLS / HLS
add("rls_provinsi", 1429, "Rata-rata lama sekolah penduduk 15+ menurut provinsi (Susenas Maret)", "Susenas Maret (tabel 1429)", satuan="Tahun", catatan=P)
add("rls_kabkota", 415, "Rata-rata lama sekolah menurut kab/kota (IPM metode baru)", "IPM metode baru (tabel 415)", satuan="Tahun", catatan="Memuat juga baris provinsi dan nasional.")
add("rls_kabkota", 459, "Rata-rata lama sekolah menurut kab/kota dan jenis kelamin (IPG)", "IPM metode baru, terpilah jenis kelamin (tabel 459)", satuan="Tahun", catatan="Tahun 2016 hanya tingkat provinsi (catatan BPS).")
add("rls_kabkota", 5, "Rata-rata lama sekolah menurut kab/kota (IPM metode lama)", "IPM metode lama (tabel 5)", satuan="Tahun", catatan="Metode lama, sampai 2013; tidak sebanding dengan metode baru. Klungkung (5105) 1996, 1999, 2002 = 75,8 di sumber (mustahil untuk tahun sekolah; sama dengan angka melek huruf), tidak dikoreksi.")
add("hls_kabkota", 417, "Harapan lama sekolah menurut kab/kota (IPM metode baru)", "IPM metode baru (tabel 417)", satuan="Tahun", catatan="Memuat juga baris provinsi dan nasional.")
add("hls_kabkota", 457, "Harapan lama sekolah menurut kab/kota dan jenis kelamin (IPG)", "IPM metode baru, terpilah jenis kelamin (tabel 457)", satuan="Tahun", catatan="Tahun 2016 hanya tingkat provinsi (catatan BPS).")
# --- 4.5.1 paritas
add("rasio_partisipasi_provinsi", 1455, "Rasio APM perempuan/laki-laki menurut provinsi dan jenjang (4.5.1)", "Susenas Maret (tabel 1455)", satuan="Rasio", catatan="Rasio, bukan persen. " + P)
add("rasio_partisipasi_provinsi", 1527, "Rasio APK perempuan/laki-laki perguruan tinggi menurut provinsi (4.5.1)", "Susenas Maret (tabel 1527)", satuan="Rasio")
add("rasio_partisipasi_provinsi", 2600, "Rasio APK PT perempuan/laki-laki menurut provinsi (4.5.1*, SDGs 2025)", "BPS SDGs 2025 (tabel 2600)", satuan="Rasio")
add("rasio_partisipasi_provinsi", 2595, "Rasio APK SMA kuintil terendah/tertinggi menurut provinsi (4.5.1*)", "BPS SDGs 2025 (tabel 2595)", satuan="Rasio")
add("apk_pt_provinsi", 1443, "APK perguruan tinggi (19-23 tahun) menurut provinsi", "Susenas Maret (tabel 1443)", satuan="Persen", catatan=P)
# --- anak tidak sekolah, sarana (Dapodik), kemampuan membaca (INAP)
for v, n in ((1984, "daerah"), (1986, "jenis kelamin"), (1988, "kuintil pengeluaran")):
    add("anak_tidak_sekolah_nasional", v, f"Angka anak tidak sekolah menurut jenjang dan {n}, nasional", f"Susenas (tabel {v})", persen=True, satuan="Persen", **NAS)
add("sekolah_sarana_nasional", 1794, "Proporsi sekolah dengan akses listrik (4.a.1), nasional", "Dapodik Kemdikbud (tabel 1794)", persen=True, **NAS)
add("sekolah_sarana_nasional", 1796, "Proporsi sekolah dengan akses komputer (4.a.1), nasional", "Dapodik Kemdikbud (tabel 1796)", persen=True, **NAS)
add("sekolah_sarana_nasional", 1797, "Proporsi sekolah dengan sumber air layak (4.a.1), nasional", "Dapodik Kemdikbud (tabel 1797)", persen=True, **NAS)
add("sekolah_sarana_nasional", 1798, "Proporsi sekolah dengan toilet terpisah (4.a.1), nasional", "Dapodik Kemdikbud (tabel 1798)", persen=True, **NAS)
add("guru_kualifikasi_nasional", 1799, "Guru bersertifikat pendidik dan berkualifikasi minimal S1 (4.c.1), nasional", "Kemdikbud (tabel 1799)", persen=True, satuan="Persen",
    catatan="Tahun = awal tahun ajaran (2018 = TA 2018/2019). Hanya sampai 2018.", **NAS)
add("akreditasi_sekolah_nasional", 1419, "Persentase SD/SMP/SMA berakreditasi minimal B, nasional", "Kemdikbud (tabel 1419)", persen=True, **NAS)
add("kemampuan_membaca_sd_nasional", 1417, "Anak kelas 4 SD menurut kemampuan membaca/matematika/sains (INAP, 4.1.1), nasional", "INAP Puspendik 2017 (tabel 1417)", persen=True,
    catatan="Hanya 2017, satu kali; rincian = mata pelajaran | kategori (Kurang/Cukup/Baik/Total).", **NAS)

KODES = list(dict.fromkeys(c["kode"] for c in D))
RENT = {"rls": (0, 20), "hls": (0, 25)}


def ambil():
    B.KEY = B._key()
    if not B.KEY: sys.exit("Set BPS_API_KEY_FILE")
    os.makedirs(B.RAW, exist_ok=True)
    kp = os.path.join(B.DATA, "katalog.csv")
    ada = {r[0] for r in list(csv.reader(open(kp, encoding="utf-8")))[1:]}
    hari = date.today().isoformat(); baru = []; diagall = {}
    for kode in KODES:
        if kode in ada: print("lewati (sudah di katalog)", kode); continue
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
            baru += kat_k
    if baru:
        with open(kp, "a", newline="", encoding="utf-8") as f:  # hanya menambah
            csv.writer(f).writerows(baru)
    json.dump(diagall, open(os.environ.get("DIAG_OUT", "/dev/null"), "w"), ensure_ascii=False)
    if B.GAGAL: print("Permintaan gagal:", [g[0] for g in B.GAGAL])


def cek():
    for kode in KODES:
        R = B.baca(kode)
        ks = [(r["kode_wilayah"], r["rincian"], r["tahun"], r["periode"], r["seri"], r["var_id"]) for r in R]
        assert len(ks) == len(set(ks)), f"duplikat di {kode}"
        for r in R:
            c = next(c for c in D if c["kode"] == kode and c["var"] == int(r["var_id"])); x = float(r["nilai"])
            if c.get("persen"): assert 0 <= x <= 100, (kode, r)
            if kode.startswith("rls") and not (r["var_id"] == "5" and r["kode_wilayah"] == "5105" and x == 75.8):  # anomali sumber, dicatat
                assert 0 <= x <= 20, (kode, r)
            if kode.startswith("hls"): assert 0 <= x <= 25, (kode, r)
        print(f"OK {kode}: {len(R)} baris")
        per = defaultdict(lambda: defaultdict(set))
        for r in R: per[(r["var_id"], r["tingkat"])][int(r["tahun"])].add(r["kode_wilayah"])
        for (v, tk), by in sorted(per.items()):
            print(f"   var{v} {tk}: ", " ".join(f"{y}:{len(s)}" for y, s in sorted(by.items())))


if __name__ == "__main__":
    {"ambil": ambil, "cek": cek}[sys.argv[1]]()
