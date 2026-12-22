#!/usr/bin/env python3
"""IKLH dan komponennya per kab/kota dari publikasi Statistik KemenLH/BPLH (PDF berteks, bukan pindaian).

Pakai:  python3 -I olah_pdf_klh.py <folder proyek>
Baca data/raw/klh/*.pdf menurut daftar TABEL di bawah (plus IKLH 2021-2022 dari JSON portal), tulis data/iklh_kabkota.csv (format tidy proyek)
dan tambah/ganti barisnya di data/katalog.csv. Tabel dibaca dari posisi kata: baris penomoran kolom
(1 2 3 ...) memberi titik tengah tiap kolom; nomor urut di kolom pertama memberi baris.
"""
import csv, json, os, re, sys, unicodedata
from collections import defaultdict
import pymupdf

ROOT = sys.argv[1]
DATA = os.path.join(ROOT, "data")
RAW = os.path.join(DATA, "raw", "klh")
KODE = "iklh_kabkota"
SUMBER = "Statistik Lingkungan Hidup Vol. I 2025 (data s.d. 2024), KemenLH/BPLH"
# IKLH kab/kota 2021-2022: hanya ada di portal statistik.kemenlh.go.id (API JSON, disimpan di raw/klh). Nilai 0 = belum dihitung.
PORTAL = "portal_iklh_kabkota.json"
# Portal mencatat Kep. Tanimbar (8101) dua kali sebagai "Maluku Tenggara" 8102. Nilai ini = Tanimbar menurut
# tabel 5.6 Statistik KLHK 2022 (80,77) dan rumus komponen 8101 (2021: 79,98); Maluku Tenggara 2022 = 51,83.
SALAH_KODE = {("8102", "2021", "79.98"): "8101", ("8102", "2022", "80.77"): "8101"}
SUMBER_PORTAL = "Portal Statistik KemenLH/BPLH (statistik.kemenlh.go.id), Indeks Kualitas Lingkungan Hidup (IKLH) kab/kota"

# (var_id, nama, berkas, halaman PDF awal-akhir, peran kolom). Peran: no, nama, prov, tahun (angka), lain (abaikan)
Y = lambda *a: [str(x) for x in a]
TABEL = [
    ("klh_iklh", "Indeks Kualitas Lingkungan Hidup (IKLH) kab/kota", "statistik_klh_2024.pdf", (87, 101), ["no", "nama", "prov"] + Y(2024)),
    ("klh_ika", "Indeks Kualitas Air (IKA) kab/kota", "statistik_klh_2024.pdf", (103, 125), ["no", "nama", "prov"] + Y(2020, 2021, 2022, 2023, 2024)),
    ("klh_iku", "Indeks Kualitas Udara (IKU) kab/kota", "statistik_klh_2024.pdf", (147, 185), ["no", "prov", "nama"] + Y(2020, 2021, 2022, 2023, 2024) + ["lain"]),
    ("klh_iktl", "Indeks Kualitas Tutupan Lahan (IKTL) kab/kota", "statistik_klh_2024.pdf", (207, 226), ["no", "nama", "prov"] + Y(2021, 2022, 2023, 2024)),
    ("klh_ikl", "Indeks Kualitas Lahan (IKL) kab/kota", "statistik_klh_2024.pdf", (229, 248), ["no", "nama", "prov"] + Y(2021, 2022, 2023, 2024)),
    ("klh_ikeg", "Indeks Kualitas Ekosistem Gambut (IKEG) kab/kota (hanya kab bergambut)", "statistik_klh_2024.pdf", (28, 32), ["no", "prov", "nama"] + Y(2020, 2021, 2022, 2023, 2024)),
]
# baris yang dilewati: IKA mencantumkan Kab. Kepulauan Tanimbar (lengkap 2020-2024) dan nama lamanya
# Maluku Tenggara Barat (hanya 2021, nilai beda: 66,67 vs 55). Kabupaten yang sama; nama lama dibuang.
BUANG = {("klh_ika", "malukutenggarabarat")}
ANGKA = re.compile(r"^\d+(\.\d+)?$")
PROV_ALIAS = {"nanggroeacehdarussalam": "aceh", "jakarta": "dkijakarta", "daerahkhususibukotajakarta": "dkijakarta",
              "daerahistimewayogyakarta": "diyogyakarta", "kepulauanbangkabelitung": "kepbangkabelitung",
              "bangkabelitung": "kepbangkabelitung", "kepbangkabelitung": "kepbangkabelitung", "kepriau": "kepulauanriau"}
# nama di PDF yang beda ejaan dengan nama BPS (kunci = hasil norm(), nilai = norm nama BPS)
KAB_ALIAS = {"toba": "tobasamosir", "pakpakbarat": "pakpakbharat", "kotapadangsidempuan": "kotapadangsidimpuan",
             "admkepulauanseribu": "kepulauanseribu", "pangkajenekepulauan": "pangkajenedankepulauan",
             "kepulauansiautagulandangbiaro": "siautagulandangbiaro", "pasangkayu": "mamujuutara",
             "kepulauantanimbar": "malukutenggarabarat", "meranti": "kepulauanmeranti", "selayar": "kepulauanselayar"}


def norm(s):
    s = unicodedata.normalize("NFKD", s).lower().replace("kab.", "kabupaten ")
    s = re.sub(r"^\s*kabupaten\s+", "", s)
    return re.sub(r"[^a-z]", "", s)


def kolom_tengah(words, n):
    """Titik tengah x tiap kolom dari baris penomoran 1..n."""
    per_y = defaultdict(list)
    for w in words:
        if re.fullmatch(r"\d+", w[4]): per_y[round(w[1])].append(w)
    for y in sorted(per_y):
        ws = sorted(per_y[y], key=lambda w: w[0])
        if [w[4] for w in ws] == [str(i) for i in range(1, n + 1)]:
            return y, [(w[0] + w[2]) / 2 for w in ws]
    return None, None


def baca_tabel(doc, hal, peran):
    rows = []
    for p in range(hal[0], hal[1] + 1):
        words = doc[p - 1].get_text("words")
        y0, cx = kolom_tengah(words, len(peran))
        assert cx, f"baris penomoran kolom tidak ketemu di halaman {p}"
        cari = lambda x: min(range(len(cx)), key=lambda i: abs(cx[i] - x))
        kaki = doc[p - 1].rect.height * 0.92  # kaki halaman: nomor halaman dan judul publikasi
        isi = [w for w in words if y0 + 3 < w[1] < kaki and not w[4].startswith("Sumber")]
        sumber = [w[1] for w in words if w[4] == "Sumber" and w[1] > y0]  # "Sumber Daya" di kepala halaman bukan catatan sumber
        if sumber: isi = [w for w in isi if w[1] < min(sumber) - 1]
        jangkar = [w for w in isi if peran[cari((w[0] + w[2]) / 2)] == "no" and re.fullmatch(r"\d+", w[4])]
        jangkar.sort(key=lambda w: w[1])
        sel = defaultdict(lambda: defaultdict(list))
        for w in isi:
            if w in jangkar: continue
            yc = (w[1] + w[3]) / 2
            a = min(jangkar, key=lambda j: abs((j[1] + j[3]) / 2 - yc))
            if ANGKA.match(w[4]) or w[4] == "-":
                kol = peran[cari((w[0] + w[2]) / 2)]
            else:  # teks hanya ke kolom teks (bukan nomor urut)
                teks = [i for i, r in enumerate(peran) if r in ("nama", "prov", "lain")]
                kol = peran[min(teks, key=lambda i: abs(cx[i] - (w[0] + w[2]) / 2))]
            sel[int(a[4])][kol].append(w)
        for no in sorted(sel):
            r = {k: " ".join(w[4] for w in sorted(v, key=lambda w: (round(w[1]), w[0]))) for k, v in sel[no].items()}
            r["no"] = no; r["hal"] = p; rows.append(r)
    return rows


def main():
    kab = [f["properties"] for f in json.load(open(os.path.join(DATA, "geo", "kabkota.geojson")))["features"]]
    prov = {PROV_ALIAS.get(norm(f["properties"]["nama"]), norm(f["properties"]["nama"])): f["properties"]["kode"][:2]
            for f in json.load(open(os.path.join(DATA, "geo", "provinsi.geojson")))["features"]}
    idx = {(k["kode"][:2], norm(n.replace("KABUPATEN ", ""))): k for k in kab for n in (k["nama_geo"], k["nama"])}
    out, kat, gagal = [], [], []
    for var, nama, berkas, hal, peran in TABEL:
        doc = pymupdf.open(os.path.join(RAW, berkas))
        tahun = [c for c in peran if c.isdigit()]
        rows = baca_tabel(doc, hal, peran)
        nos = [r["no"] for r in rows]
        assert len(nos) == len(set(nos)), (var, "nomor urut kembar")
        n = 0
        for r in rows:
            pv = norm(r.get("prov", "")); pv = PROV_ALIAS.get(pv, pv)
            kp = prov.get(pv)
            nm = norm(r.get("nama", ""))
            if (var, nm) in BUANG: print("  lewati", var, r); continue
            nm = KAB_ALIAS.get(nm, nm)
            k = idx.get((kp, nm)) if kp else None
            if not k:  # nama sama di provinsi lain tidak ada untuk kab; cocokkan tanpa provinsi bila unik
                cand = [v for (p2, n2), v in idx.items() if n2 == nm]
                k = cand[0] if len(cand) == 1 else None
            if not k: gagal.append((var, r["no"], r.get("nama"), r.get("prov"))); continue
            for t in tahun:
                v = r.get(t, "").strip()
                if " " in v and ANGKA.match(v.replace(" ", "")): v = v.replace(" ", "")  # angka terpotong jadi dua kata, mis. "100.0 0"
                if v in ("", "-"): continue
                assert ANGKA.match(v) and 0 <= float(v) <= 100, (var, r)
                out.append([k["kode"], k["nama"], "kabkota", "", t, "Tahun", v, f"{SUMBER}, {nama}", var]); n += 1
        kat.append((var, nama, len(rows), n, f"{berkas} hal PDF {hal[0]}-{hal[1]}"))
        print(f"{var}: {len(rows)} baris tabel (nomor {min(nos)}-{max(nos)}), {n} angka")
    # IKLH 2021-2022 dari portal. Kode Papua/Papua Barat masih kode lama (91xx/94xx), jadi kode yang tidak ada di peta dicocokkan lewat nama.
    kode = {k["kode"]: k for k in kab}
    n = 0
    for r in json.load(open(os.path.join(RAW, PORTAL), encoding="utf-8"))["data"]["details"]:
        v = float(r["nilai"])
        if v == 0: continue
        assert 0 < v <= 100, r
        k = kode.get(SALAH_KODE.get((r["id_kota"], r["tahun"], r["nilai"]), r["id_kota"]))
        if not k:
            cand = {id(x): x for (p2, n2), x in idx.items() if n2 == norm(r["city"])}
            k = next(iter(cand.values())) if len(cand) == 1 else None
        if not k: gagal.append(("portal", r["id_kota"], r["city"], r["province"])); continue
        out.append([k["kode"], k["nama"], "kabkota", "", r["tahun"], "Tahun", r["nilai"], SUMBER_PORTAL, "klh_iklh"]); n += 1
    print(f"portal klh_iklh: {n} angka")
    if gagal:
        print("TIDAK COCOK:", len(gagal)); [print("  ", g) for g in gagal[:40]]
        sys.exit(1)
    kunci = [(r[0], r[4], r[8]) for r in out]
    dup = {k for k in kunci if kunci.count(k) > 1}
    assert not dup, ("kab/kota tercatat dua kali", sorted(dup)[:10])
    out.sort(key=lambda r: (r[8], r[0], r[4]))
    with open(os.path.join(DATA, KODE + ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["kode_wilayah", "wilayah", "tingkat", "rincian", "tahun", "periode", "nilai", "seri", "var_id"]); w.writerows(out)
    print("tulis", KODE, len(out), "baris")
    # katalog
    kp = os.path.join(DATA, "katalog.csv")
    with open(kp, encoding="utf-8") as f: rd = csv.reader(f); head = next(rd); lama = [r for r in rd if r[0] != KODE]
    from datetime import date
    for var, nama, nb, n, letak in kat:
        th = sorted({r[4] for r in out if r[8] == var})
        row = dict(zip(head, [""] * len(head)))
        row.update(kode=KODE, nama=nama, var_id=var, judul_bps=nama, satuan="Indeks (0-100)", tingkat="kabkota",
                   tahun_awal=th[0], tahun_akhir=th[-1], jumlah_angka=str(sum(r[8] == var for r in out)),
                   seri=f"{SUMBER}, {nama}" + (f" (2024); {SUMBER_PORTAL} (2021-2022)" if var == "klh_iklh" else ""),
                   catatan=f"Sumber KemenLH, bukan BPS. Diparse dari {letak}. IKLH kab/kota = 0,376 IKA + 0,405 IKU + 0,219 IKTL (PermenLHK 27/2021; beda rumus dengan provinsi). Cek: 468 dari 499 IKLH 2024 cocok dengan rumus; 28 kab bergambut memakai IKL sebagai ganti IKTL; 3 (Kuantan Singingi, Kep. Meranti, Kep. Selayar) beda di sumber. " + (" IKLH 2021-2022 dari API portal statistik.kemenlh.go.id (nilai 0 = belum dihitung, dibuang; 2021 hanya 382 kab); 2022 sama persis dengan tabel 5.6 Statistik KLHK 2022 (253 baris dicek); 795 dari 810 cocok rumus dengan komponen publikasi 2025, 15 beda semua tahun 2021. IKLH kab 2023 tidak ditemukan di sumber nasional; tidak dihitung dari komponen." if var == "klh_iklh" else ""),
                   url_tanpa_key="https://kemenlh.go.id/dashboard/public/storage/publications/1hxMcuDg2lS4Jmzj7WLrv5C7DFanJRSeBdlmKJsq.pdf",
                   diambil=date.today().isoformat())
        lama.append([row[h] for h in head])
    with open(kp, "w", newline="", encoding="utf-8") as f: w = csv.writer(f); w.writerow(head); w.writerows(lama)


if __name__ == "__main__":
    main()
