#!/usr/bin/env python3
"""Bersihkan CSV di data/ setelah diambil. Jalankan ulang setiap habis ambil_bps*.py (aman diulang).

1. Kab/kota yang tercatat dua kali, dengan kode lama (sebelum pemekaran: Papua 91xx/94xx, Kaltim 64xx)
   dan kode sekarang, dengan nilai sama persis: baris kode lama dibuang.
   Kode lama yang tidak punya kembaran tetap disimpan (dipetakan di bangun_db.py).
2. Nilai 0 yang bukan angka sungguhan (lihat NOL_PALSU): dibuang.
3. Angkatan kerja: jumlah penganggur yang tidak sama dengan AK - bekerja (salah ketik di sumber): dibuang.
4. PDRB kab/kota tahunan bernilai 0 untuk daerah yang belum dimekarkan: seluruh baris daerah-tahun itu dibuang.
5. PMA 2019 di tabel 2381: isinya jumlah proyek (tabel 2379), bukan juta US$: dibuang. Pakai tabel 1840.
6. Ekspor/impor "Tahunan" pada tahun yang belum ada Desembernya: baru jumlah sebagian tahun, dibuang.
7. Pekerja menurut sektor (tabel 2333) Februari 2026, provinsi: nomor catatan kaki "2" menempel di ujung angka
   (pertanian DKI 71942, seharusnya 7194). Dibetulkan; buktinya jumlah sektor kembali sama dengan total.
   Status pekerjaan (tabel 2335) provinsi Februari 2026 kena hal yang sama.
Setiap baris yang dibuang atau dibetulkan dicatat di data/dibersihkan.csv beserta alasannya; jumlah_angka di katalog ikut diperbarui.
"""
import csv, glob, math, os
from collections import Counter

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
LOG = os.path.join(DATA, "dibersihkan.csv")
CATATAN_KAKI = {"pekerja_sektor_provinsi": 18, "status_pekerjaan_provinsi": 8}  # berkas -> banyaknya rincian kalau lengkap (termasuk total)
LEWATI = {"katalog.csv", "dibersihkan.csv"}

# berkas -> alasan. TPT kab/kota 0 = tidak ada penganggur di sampel Sakernas, bukan TPT nol sungguhan.
NOL_PALSU = {"tpt_kabkota": "TPT 0: tidak ada penganggur dalam sampel Sakernas kab/kota (estimasi tidak andal), bukan nol sungguhan"}


def baca(p):
    with open(p, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def tulis(p, kolom, rows):
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, kolom); w.writeheader(); w.writerows(rows)


def penganggur_cocok(ak, r):
    k = (r["kode_wilayah"], r["tahun"], r["periode"])
    return abs(ak[k + ("Jumlah AK",)] - ak[k + ("Bekerja",)] - float(r["nilai"])) <= 2


def lepas_catatan_kaki(kode, rows):
    """Aturan 7. Hanya provinsi-periode yang jumlah sektornya melebihi total. Mengembalikan catatan perubahan."""
    per, lama, log = {}, {}, []
    for r in rows:
        per.setdefault((r["kode_wilayah"], r["tahun"], r["periode"]), {})[r["rincian"]] = r
    n = lambda r: int(float(r["nilai"]))
    jumlah = lambda x: sum(n(r) for k, r in x.items() if k != "Total")
    rusak = {k for k, x in per.items() if "Total" in x and jumlah(x) > n(x["Total"]) + 5}
    for k, x in per.items():
        if k not in rusak:
            for s, r in x.items(): lama.setdefault((k[0], s), []).append(n(r))
    for k in sorted(rusak):
        x = per[k]
        assert k[1:] == ("2026", "Februari"), k  # pola lain harus diperiksa dulu
        def lepas(r):
            log.append({"berkas": kode, "alasan": f"Nomor catatan kaki 2 menempel di ujung angka; dibetulkan jadi {n(r) // 10}", **r})
            r["nilai"] = str(n(r) // 10)
        calon = [r for s, r in x.items() if s != "Total" and r["nilai"].endswith("2")]
        for r in list(calon):  # sepersepuluhnya lebih dekat ke median periode sebelumnya
            m = sorted(lama[k[0], r["rincian"]])[len(lama[k[0], r["rincian"]]) // 2]
            if abs(math.log(max(n(r) // 10, 1) / m)) < abs(math.log(n(r) / m)):
                lepas(r); calon.remove(r)
        for r in sorted(calon, key=n):
            if jumlah(x) > n(x["Total"]): lepas(r)
        sisa = 1 - jumlah(x) / n(x["Total"])  # sisa = sektor yang disembunyikan BPS
        assert 0 <= sisa < .04 and (len(x) < CATATAN_KAKI[kode] or sisa < 1e-4), (k, sisa)
    return log


def main():
    # kode kab/kota sekarang = struktur 514 kab/kota di data kemiskinan terbaru (sama dengan bangun_db.py)
    _, mk = baca(os.path.join(DATA, "miskin_persen_kabkota.csv"))
    akhir = max(r["tahun"] for r in mk)
    baku = {r["kode_wilayah"] for r in mk if r["tahun"] == akhir and r["tingkat"] == "kabkota"}
    assert len(baku) == 514, len(baku)

    _, log = baca(LOG) if os.path.exists(LOG) else (None, [])
    dibuang, dibetulkan = Counter(), 0
    for p in sorted(glob.glob(os.path.join(DATA, "*.csv"))):
        kode = os.path.basename(p)[:-4]
        if kode + ".csv" in LEWATI: continue
        kolom, rows = baca(p)
        if not {"kode_wilayah", "wilayah", "tingkat", "tahun", "nilai"} <= set(kolom or []): continue
        kunci = lambda r, kw: (kw, r["wilayah"].replace("BULONGAN", "BULUNGAN"), r.get("rincian", ""), r["tahun"], r.get("periode", ""), r.get("var_id", ""), r.get("seri", ""), r["nilai"])
        ada = {kunci(r, r["kode_wilayah"]) for r in rows if r["kode_wilayah"] in baku}
        kembar = {k[1:] for k in ada}
        ak = {}
        if kode == "angkatan_kerja_provinsi":
            for r in rows: ak[r["kode_wilayah"], r["tahun"], r["periode"], r["rincian"]] = float(r["nilai"])
        belum_ada = {(r["kode_wilayah"], r["tahun"]) for r in rows if r["rincian"] == "PDRB" and float(r["nilai"]) == 0} if kode.startswith("pdrb_kabkota_tahunan") else set()
        proyek = {(r["kode_wilayah"], r["tahun"], r["periode"]): r["nilai"] for r in rows if r["var_id"] == "2379"} if kode == "investasi_pma" else {}
        desember = {r["tahun"] for r in rows if r["periode"] == "Desember"} if kode in ("ekspor_nasional", "impor_nasional") else None
        simpan = []
        betul = lepas_catatan_kaki(kode, rows) if kode in CATATAN_KAKI else []
        if betul:
            log += betul; dibetulkan += len(betul)
            tulis(p, kolom, rows)
            print(f"{kode}: {len(betul)} angka dibetulkan")
        for r in rows:
            alasan = None
            if (r["tingkat"] == "kabkota" and r["kode_wilayah"] not in baku
                    and kunci(r, "")[1:] in kembar):
                alasan = "Kode wilayah lama; baris yang sama persis ada dengan kode sekarang"
            elif kode in NOL_PALSU and float(r["nilai"]) == 0:
                alasan = NOL_PALSU[kode]
            elif ak and r["rincian"] == "Jumlah Pengangguran" and not penganggur_cocok(ak, r):
                alasan = "Jumlah penganggur != jumlah AK - bekerja (salah ketik di sumber; TPT tabel 2562 tetap benar)"
            elif (r["kode_wilayah"], r["tahun"]) in belum_ada:
                alasan = "PDRB 0: daerah belum dimekarkan pada tahun itu"
            elif proyek and r["var_id"] == "2381" and r["tahun"] == "2019":
                assert float(r["nilai"]) == float(proyek[r["kode_wilayah"], r["tahun"], r["periode"]]), r  # gagal = BPS sudah memperbaiki; hapus aturan ini
                alasan = "PMA 2019 tabel 2381 berisi jumlah proyek, bukan juta US$ (salah di sumber; pakai tabel 1840)"
            elif desember is not None and r["periode"] == "Tahunan" and r["tahun"] not in desember:
                alasan = "Berlabel Tahunan tetapi baru jumlah sebagian tahun (belum ada Desember)"
            if alasan:
                log.append({"berkas": kode, "alasan": alasan, **r}); dibuang[kode, r.get("var_id", "")] += 1
            else:
                simpan.append(r)
        if len(simpan) != len(rows):
            tulis(p, kolom, simpan)
            print(f"{kode}: {len(rows)} -> {len(simpan)} baris")

    if dibuang or dibetulkan:
        kolom_log = ["berkas", "alasan"] + [k for k in ("kode_wilayah", "wilayah", "tingkat", "rincian", "tahun", "periode", "nilai", "seri", "var_id")]
        # berkas yang diambil ulang akan dibuang lagi: simpan satu catatan per baris (yang terbaru)
        unik = {tuple(r.get(k, "") for k in kolom_log if k not in ("alasan", "seri")): {k: r.get(k, "") for k in kolom_log} for r in log}
        tulis(LOG, kolom_log, list(unik.values()))
        kp = os.path.join(DATA, "katalog.csv")
        kk, kat = baca(kp)
        for r in kat:
            if (r["kode"], r["var_id"]) in dibuang:
                r["jumlah_angka"] = str(int(r["jumlah_angka"]) - dibuang[r["kode"], r["var_id"]])
        tulis(kp, kk, kat)
    else:
        print("tidak ada yang perlu dibersihkan")

    # cek: tidak ada lagi kembar kode lama, tidak ada nol palsu
    for p in sorted(glob.glob(os.path.join(DATA, "*.csv"))):
        if os.path.basename(p) in LEWATI: continue
        kolom, rows = baca(p)
        if not {"kode_wilayah", "tingkat"} <= set(kolom or []): continue
        kode = os.path.basename(p)[:-4]
        sekarang = {(r["wilayah"], r.get("rincian", ""), r["tahun"], r.get("periode", ""), r.get("var_id", ""), r.get("seri", ""), r["nilai"])
                    for r in rows if r["kode_wilayah"] in baku}
        assert not any(r["tingkat"] == "kabkota" and r["kode_wilayah"] not in baku and
                       (r["wilayah"], r.get("rincian", ""), r["tahun"], r.get("periode", ""), r.get("var_id", ""), r.get("seri", ""), r["nilai"]) in sekarang
                       for r in rows), kode
        assert kode not in NOL_PALSU or all(float(r["nilai"]) != 0 for r in rows), kode
        if kode == "angkatan_kerja_provinsi":
            ak = {(r["kode_wilayah"], r["tahun"], r["periode"], r["rincian"]): float(r["nilai"]) for r in rows}
            assert all(penganggur_cocok(ak, r) for r in rows if r["rincian"] == "Jumlah Pengangguran"), kode
    print("cek OK")


if __name__ == "__main__":
    main()
