#!/usr/bin/env python3
"""Pecah data/database.duckdb jadi berkas JSON kecil untuk situs (situs/data/).

Pakai: python3 ekspor_web.py
Hasil: katalog.json (daftar indikator, wilayah, tujuan), peta.json (bentuk wilayah),
       s/<id>.json (angka total satu seri) dan s/<id>.<rincian>.json (angka per kategori, dimuat saat dipilih).
Seri yang beda metode atau sumber tidak pernah disambung: masing-masing jadi pilihan sendiri.
"""
import base64, json, os, re, shutil
from collections import defaultdict
import duckdb
from keterangan_web import KET, CATATAN, SATUAN, LABEL, ARAH, ACUAN
from pemekaran_web import pemekaran
from tokoh_web import gambar

HERE = os.path.dirname(os.path.abspath(__file__))
KELUAR = os.path.join(HERE, "situs", "data")
TINGKAT = {"nasional": "nas", "provinsi": "prov", "kabkota": "kab"}
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
# tabel yang metode dan sumbernya sama, hanya beda isi (total, jenis kelamin, komponen): disatukan jadi satu pilihan
GABUNG = [("ipm", {"2205", "2271"}), ("ipm", {"413", "462"}), ("rata_lama_sekolah", {"415", "459"}), ("harapan_lama_sekolah", {"417", "457"}),
          ("umur_harapan_hidup", {"414", "455"}), ("pengeluaran_per_kapita", {"416", "461"}), ("demokrasi", {"2159", "2160"})]
# isinya sama persis dengan tabel kab/kota yang juga memuat provinsi (dicek di cek_kembar)
KEMBAR = {("ipm", 170): 168, ("ipm", 171): 169}
# angka kab/kota dari buku KemenLH yang melarang memperbanyak tanpa izin: tidak ditampilkan sampai ada izinnya
TANPA_IZIN = "Statistik Lingkungan Hidup Vol. I 2025"
DESIMAL = {"gini": 3, "ikg": 3}  # indeks 0-1 yang bedanya baru kelihatan di angka ketiga
JUMLAHKAN = {"imk_usaha", "imk_tenaga_kerja", "imk_nilai_tambah", "pekerja_sektor", "emisi_grk"}  # kategorinya habis dibagi, total = jumlah
# indikator hitungan yang belum ada di tabel indikator: nama, tujuan, disisipkan setelah indikator ini
BARU = {"pertumbuhan_ekonomi": ("Pertumbuhan ekonomi", [0, 8]), "padi_hasil": ("Hasil padi per hektar", [2]), "porsi_industri": ("Porsi industri pengolahan dalam PDB/PDRB", [9]),
        "porsi_pekerja_industri": ("Porsi pekerja industri pengolahan", [9]), "masak_bersih": ("Memasak dengan gas atau listrik", [7]), "listrik_per_kapita": ("Listrik per penduduk", [7])}
FREK = {("inflasi", "1", "bulanan"): "dibanding bulan lalu", ("inflasi", "1", "tahunan"): "Desember ke Desember"}
UTAMA = {"inflasi": "2263"}  # tabel yang dibuka pertama; tanpa ini yang paling baru
PENDEK = {"Pajak dikurangi subsidi": "Pajak", "Pengeluaran Konsumsi Rumah Tangga": "Rumah tangga", "Pengeluaran Konsumsi LNPRT": "LNPRT", "Pengeluaran Konsumsi Pemerintah": "Pemerintah",
          "Pembentukan Modal Tetap Bruto": "Investasi", "Perubahan Inventori": "Inventori", "Net Ekspor": "Net ekspor", "Diskrepansi Statistik": "Diskrepansi",
          "Industri (termasuk tambang, listrik, air, konstruksi)": "Industri", "Kehutanan dan penggunaan lahan lainnya (FOLU)": "Hutan & lahan", "Proses industri dan penggunaan produk (IPPU)": "Proses industri"}
PENGELUARAN = {"1. Pengeluaran Konsumsi Rumahtangga": "Pengeluaran Konsumsi Rumah Tangga", "2. Pengeluaran Konsumsi LNPRT": "Pengeluaran Konsumsi LNPRT",
               "3. Pengeluaran Konsumsi Pemerintah": "Pengeluaran Konsumsi Pemerintah", "4. Pembentukan Modal Tetap Domestik Bruto": "Pembentukan Modal Tetap Bruto",
               "5. Perubahan Inventori": "Perubahan Inventori", "Diskrepansi Statistik": "Diskrepansi Statistik", "Total": "Total"}
UMUR = {"0-4": "0–14", "5-9": "0–14", "10-14": "0–14", "65-69": "65+", "70-74": "65+", "75+": "65+"}


def kategori(ind, var, k):
    """Nama kategori yang dipakai situs, atau None kalau rinciannya tidak dipakai."""
    if ind == "pdrb_pengeluaran" and re.match(r"\d\.|Diskrep", k):
        if k[:2] in ("6.", "7.") and "|" not in k:
            return "Net Ekspor"  # ekspor dikurangi impor, tanda minus diberi di baca()
        return PENGELUARAN.get(k)
    if ind == "pdrb_lapangan_usaha" and "PAJAK" in k:
        return "Pajak dikurangi subsidi"  # hanya ada di PDB nasional
    if ind == "pdrb_lapangan_usaha" and k != "Total" and not k.startswith("Sektor"):
        m = re.match(r"([A-Z](?:,[A-Z])*)\.? (.+)", k)
        return f"{m[1]} {m[2]}" if m and not re.search("NILAI TAMBAH", k) else None
    if ind == "emisi_grk" and var == "2287":
        return {"TOTAL PENGGUNAAN EMISI": "Total", "TOTAL PENYEDIAAN EMISI": None, "Arus ke lingkungan": None, "Total Lapangan Usaha": None}.get(k, k)
    if ind == "angkatan_kerja":
        return {"Jumlah AK": "Total", "Jumlah Pengangguran": "Penganggur"}.get(k, k)
    return "Lainnya" if k == "Lainnya(1)" else k


def pendek(k):
    m = re.match(r"([A-Z](?:,[A-Z])*) [A-Z]", k)
    return PENDEK.get(k) or (m[1] if m else k.replace("Sektor ", "").replace("Indeks Kualitas ", ""))


# indikator hitungan -> nomor tabel BPS asalnya (lihat turunan.sql)
ASAL = {"pertumbuhan_ekonomi": ("533", "1956", "2194"), "pdrb_per_kapita": ("2193", "2790"), "inflasi": ("2261",), "padi_hasil": ("1498",), "porsi_industri": ("65", "2268", "2776"),
        "porsi_pekerja_industri": ("2333",), "masak_bersih": ("150",), "listrik_per_kapita": ("859", "2790")}


def sumber(ss, hitung):
    """Nama sumber, tautan [teks, alamat] ke halaman aslinya, dan tanggal data diambil."""
    s0 = ss[0]
    nama = {"Global Forest Watch": "Hansen/UMD/Google/USGS/NASA, lewat Global Forest Watch"}.get(s0["sumber"], s0["sumber"]) + (", dihitung" if hitung else "")
    var = sorted({s["var"] for s in ss if (s["var"] or "").isdigit() and "Pusat Statistik" in s["sumber"]}, key=int)
    if var:
        taut = [[v, f"https://www.bps.go.id/id/statistics-table/2/{base64.b64encode(f'{v}#2'.encode()).decode()}/data.html"] for v in var]
    elif all(re.fullmatch(r"s\d+", s["var"] or "") for s in ss):  # tabel statis BPS
        taut = [[s["var"][1:], f"https://www.bps.go.id/id/statistics-table/1/{base64.b64encode(f'{s['var'][1:]}#1'.encode()).decode()}/data.html"] for s in ss]
        var = [t[0] for t in taut]
    elif s0["metode"].startswith("Portal Statistik KemenLH") and "/publications/" in s0["url"]:
        taut = [["halaman data", "https://statistik.kemenlh.go.id/dataset?type=statistic"]]
    elif s0["sumber"] == "Global Forest Watch":
        taut = [["halaman data", "https://glad.earthengine.app/view/global-forest-change"]]
    elif s0["metode"] == "SKI 2023":
        taut = [["halaman data", "https://www.badankebijakan.kemkes.go.id/hasil-ski-2023/"]]
    else:
        assert all(s["url"].startswith("https://") and "{" not in s["url"] for s in ss), s0
        taut = [["halaman data", s0["url"]]]
    tgl = max((s["diambil"] for s in ss if s["diambil"]), default=None)
    return {"sumber": nama, "tabel": ", ".join(var), "tautan": taut, "diambil": f"{tgl.day} {BULAN[tgl.month - 1]} {tgl.year}" if tgl else ""}


def waktu(tahun, p):
    if p == "TH":
        return (tahun, 0), str(tahun)
    if p[0] == "S":  # semester Susenas = Maret dan September
        return (tahun, 3 if p == "S1" else 9), f"{'Mar' if p == 'S1' else 'Sep'} {tahun}"
    if p[0] == "T":
        return (tahun, int(p[1]) * 3), f"T{p[1]} {tahun}"
    return (tahun, int(p[1:])), f"{BULAN[int(p[1:]) - 1]} {tahun}"


def baca(db):
    """Kelompokkan baris jadi set: satu pilihan data di situs. Isi set: sel[(dimensi, kategori)][kode][(kunci waktu)] = nilai."""
    seri = {r[0]: dict(zip(("indikator", "nama", "satuan", "metode", "sumber", "berkas", "var", "url", "diambil"), r[1:])) for r in db.execute(
        "SELECT id, indikator, nama, satuan, metode, sumber, berkas, var_id, url, diambil FROM seri").fetchall()}
    tingkat = dict(db.execute("SELECT kode, tingkat FROM wilayah").fetchall())
    for (ind, a), b in KEMBAR.items():  # cek_kembar
        beda, n = db.execute("SELECT count(*) FILTER (abs(a.nilai - b.nilai) > 1e-9), count(b.nilai) = count(*) FROM nilai a LEFT JOIN nilai b ON b.seri_id = ? AND b.wilayah = a.wilayah "
                             "AND b.tahun = a.tahun AND b.periode = a.periode WHERE a.seri_id = ?", [b, a]).fetchone()
        assert seri[a]["indikator"] == ind and beda == 0 and n, (ind, a, b)
    kembar = {a for _, a in KEMBAR}

    def grup(i):
        s = seri[i]
        for n, (ind, v) in enumerate(GABUNG):
            if s["indikator"] == ind and s["var"] in v:
                return f"g{n}"
        if s["indikator"] == "penduduk":
            return "penduduk"
        if s["indikator"] == "iklh_komponen" and s["berkas"] == "iklh_kabkota":
            return "komponen"
        if s["indikator"].startswith("pdrb_") and s["indikator"] != "pdrb_per_kapita":
            return ("3 " if db.execute("SELECT count(*) FROM nilai WHERE seri_id = ? AND kategori = 'Sektor Primer'", [i]).fetchone()[0] else "17 ") + s["satuan"]
        return str(i)

    grup_seri = {i: grup(i) for i in seri}
    per = defaultdict(set)
    for i, p in db.execute("SELECT DISTINCT seri_id, periode FROM nilai WHERE janggal IS NULL").fetchall():
        per[i].add(p)
    pisah_seri = {i: any(x[0] == "T" and x != "TH" for x in x_) or sum(x[0] == "B" for x in x_) > 4 or seri[i]["indikator"] in ("pdrb_pengeluaran", "pdrb_lapangan_usaha") for i, x_ in per.items()}  # tahunan dan triwulanan/bulanan jadi pilihan terpisah
    sets = {}
    sub = set(db.execute("SELECT DISTINCT seri_id, wilayah, tahun FROM nilai WHERE periode <> 'TH' AND janggal IS NULL").fetchall())
    q = db.execute("SELECT seri_id, wilayah, tahun, periode, daerah, jenis_kelamin, umur, kategori, nilai FROM nilai WHERE janggal IS NULL AND nilai IS NOT NULL ORDER BY rowid")
    for i, w, th, p, da, jk, um, ka, v in q.fetchall():
        s = seri[i]
        if i in kembar or s["metode"].startswith(TANPA_IZIN):
            continue
        if s["indikator"] == "penduduk" and w in ("9100", "9400"):
            continue  # di tabelnya masih wilayah sebelum pemekaran; dijumlahkan dari kab/kotanya di bawah
        pisah = pisah_seri[i]
        frek = ("tahunan" if p == "TH" else "triwulanan" if p[0] == "T" else "bulanan") if pisah else ""
        if not pisah and p == "TH" and (i, w, th) in sub:
            continue  # tahun yang sudah punya angka Maret/September
        ka2 = ka
        if ka != "Total":
            ka2 = kategori(s["indikator"], s["var"], ka)
            if ka2 is None:
                continue
            if ka2 == "Net Ekspor" and ka.startswith("7."):
                v = -v
        elif s["indikator"] == "iklh_komponen" and s["berkas"] == "iklh_kabkota":
            ka2 = re.match(r"(Indeks Kualitas [^(]+)", s["nama"])[1].strip()
        lain = [("daerah", da), ("jenis_kelamin", jk), ("umur", um), ("kategori", ka2)]
        isi = [x for x in lain if x[1] != "Total"]
        if len(isi) > 1:
            continue  # silang dua rincian tidak ditampilkan
        dim = isi[0] if isi else ("", "")
        if s["indikator"] == "penduduk" and dim[0] == "umur":
            dim = ("umur", UMUR.get(dim[1], "15–64"))
        S = sets.setdefault((s["indikator"], grup_seri[i], frek), {"seri": set(), "sel": defaultdict(lambda: defaultdict(dict)), "sat": s["satuan"]})
        S["seri"].add(i)
        t = waktu(th, p)
        sel = S["sel"][dim][w]
        tambah = dim[1] == "Net Ekspor" and w == "9999" or s["indikator"] == "penduduk" and dim[0] == "umur"
        assert tambah or t not in sel, (s["indikator"], i, w, t, dim)
        sel[t] = sel.get(t, 0) + v if tambah else v
    for sel in sets[("penduduk", "penduduk", "")]["sel"].values():
        for p in ("91", "94"):
            sel[p + "00"] = {t: sum(sel[w][t] for w in kab) for kab in [[w for w in sel if w[:2] == p]] for t in sel[kab[0]]}
    for ind, w, th, p, v, sat in db.execute("SELECT * FROM turunan ORDER BY indikator, wilayah, tahun, periode").fetchall():
        frek = "" if ind != "porsi_industri" else "tahunan" if p == "TH" else "triwulanan"
        S = sets.setdefault((ind, "hitung", frek), {"seri": set(), "sel": defaultdict(lambda: defaultdict(dict)), "sat": sat})
        S["sel"][("", "")][w][waktu(th, p)] = v
    return sets, seri, tingkat


def desimal(nilai):
    besar = max(abs(v) for v in nilai)
    if besar >= 10000:
        return 0
    return next((d for d in range(3) if all(abs(round(v, d) - v) < 1e-6 for v in nilai)), 2) if besar < 1000 else 0 if all(v == round(v) for v in nilai) else 1


def main():
    db = duckdb.connect(os.path.join(HERE, "data", "database.duckdb"), read_only=True)
    sets, seri, tingkat = baca(db)
    shutil.rmtree(os.path.join(KELUAR, "s"), ignore_errors=True)
    os.makedirs(os.path.join(KELUAR, "s"))
    per_ind, titik = defaultdict(list), 0
    for (ind, g, frek), S in sets.items():
        sel = S["sel"]
        if ind in JUMLAHKAN and ("", "") not in sel:
            for d, k in list(sel):
                for w, x in sel[(d, k)].items():
                    for t in x:
                        if all(t in sel[q].get(w, {}) for q in sel if q != ("", "")):
                            sel[("", "")][w][t] = sum(sel[q][w][t] for q in sel if q != ("", ""))
        if len(sel) == 1 and ("", "") not in sel:
            sel[("", "")] = sel.pop(next(iter(sel)))
        total = sel.get(("", ""), {})
        if total and all(abs(v - 100) < .11 for x in total.values() for v in x.values()):
            del sel[("", "")]  # total 100 persen tidak ada isinya
            total = {}
        ts = sorted({t for a in sel.values() for x in a.values() for t in x})
        idx = {t: n for n, t in enumerate(ts)}
        semua = [v for a in sel.values() for x in a.values() for v in x.values()]
        dec = DESIMAL.get(ind) or desimal([v for x in total.values() for v in x.values()] or semua)
        nid = f"{ind}-{len(per_ind[ind]) + 1}"

        def larik(a):
            keluar = {}
            for w in sorted(a):
                r = [None] * len(ts)
                for t, v in a[w].items():
                    v = round(v, 4)
                    r[idx[t]] = int(v) if v == int(v) else v
                keluar[w] = r
            return keluar

        def rentang(a_s):
            r = {}
            for a in a_s:
                for w, x in a.items():
                    L = TINGKAT[tingkat[w]]
                    for t in x:
                        lo, hi = r.get(L, (10**9, -1))
                        r[L] = (min(lo, idx[t]), max(hi, idx[t]))
            return r

        dims = []
        for d in ("daerah", "jenis_kelamin", "umur", "kategori"):
            kat = [k for q, k in sel if q == d]
            if not kat:
                continue
            if d in ("daerah", "jenis_kelamin", "umur"):
                kat.sort(key=lambda k: ["Perkotaan", "Perdesaan", "Laki-laki", "Perempuan", "0–14", "15–64", "65+", "7-12", "13-15", "16-18", "19-24"].index(k))
            elif sum(bool(re.match(r"[A-Z](,[A-Z])* ", k)) for k in kat) > 10:
                gabung = {}  # ejaan nasional dan provinsi beda sedikit: disatukan lewat huruf kategorinya
                for k in kat:
                    h = k.split(" ")[0]  # "Pajak" ikut urutan terakhir lewat kunci di bawah
                    if h in gabung:
                        for w, x in sel.pop((d, k)).items():
                            assert not sel[(d, gabung[h])].get(w), (ind, k, w)
                            sel[(d, gabung[h])][w] = x
                    else:
                        gabung[h] = k
                kat = sorted(gabung.values(), key=lambda k: (k[0] == "P" and k[1] != " ", k))
            cocok = [-max(abs(v) * .01, .11 if dec else 2) <= v - sum(sel[(d, k)].get(w, {}).get(t, 0) for k in kat) <= max(abs(v) * .05, 2) for w, x in total.items() for t, v in x.items() if any(t in sel[(d, k)].get(w, {}) for k in kat)]
            habis = bool(cocok) and sum(cocok) / len(cocok) > .98 and len(kat) > 1
            nama = {"daerah": "Daerah", "jenis_kelamin": "Jenis kelamin", "umur": "Kelompok umur"}.get(d) or (
                "Komponen" if ind in ("pdrb_pengeluaran", "iklh_komponen") else "Lapangan usaha" if ind in ("pdrb_lapangan_usaha", "pekerja_sektor") else "Aspek" if ind in ("ikps", "demokrasi") else "Rincian")
            kode = {"daerah": "d", "jenis_kelamin": "j", "umur": "u", "kategori": "k"}[d]
            with open(os.path.join(KELUAR, "s", f"{nid}.{kode}.json"), "w") as fh:
                json.dump([larik(sel[(d, k)]) for k in kat], fh, separators=(",", ":"))
            dims.append({"kode": kode, "nama": nama, "kat": [[pendek(k), re.sub(r"^[A-Z](,[A-Z])* (?=[A-Z])", "", k)] for k in kat], "habis": habis, "rentang": rentang([sel[(d, k)] for k in kat])})
        if total:
            with open(os.path.join(KELUAR, "s", f"{nid}.json"), "w") as fh:
                json.dump([larik(total)], fh, separators=(",", ":"))
        ids = sorted(S["seri"])
        s0 = seri[ids[0]] if ids else {"metode": "Dihitung dari data BPS", "var": ""}
        label = LABEL.get((ind, s0["metode"])) or LABEL.get((ind, g if g == "hitung" else s0["var"])) or re.sub(r"\s*\((?:tabel|catatan BPS tabel)[^)]*\)", "", s0["metode"]).split(", KemenLH/BPLH, Indeks")[0]
        if ind.startswith("pdrb_") and ", " in S["sat"] and g != "hitung":
            label = ("3 sektor, " if g.startswith("3 ") else "") + S["sat"].split(", ")[1]
            label = label[0].upper() + label[1:]
        asal = [seri[i] for i in ids] or [s for s in seri.values() if s["var"] in ASAL[ind]]
        r = rentang(sel.values())
        per_ind[ind].append({"id": nid, "nama": label + (f", {FREK.get((ind, s0['var'], frek), frek)}" if frek and frek not in label.lower() else ""), "satuan": SATUAN.get(S["sat"], S["sat"]), "dec": dec, **sumber(asal, not ids), "total": bool(total),
                             "waktu": [t[1] for t in ts], "dim": dims, "rentang": r, "_akhir": {L: ts[hi][0][0] + (1 if frek == "tahunan" else 0) for L, (lo, hi) in r.items()}})
        titik += len(semua)
    # urutan pilihan per tingkat: paling baru dulu, lalu paling panjang; tabel kab/kota tidak ditawarkan lagi di provinsi kalau ada tabel provinsi yang selengkap itu
    kembar = []
    for ind, a in per_ind.items():
        for L in ("nas", "prov", "kab"):
            c = [s for s in a if L in s["rentang"]]
            if L != "kab":
                c = [s for s in c if "kab" not in s["rentang"] or ind.startswith("pdrb_") or not any((o["total"] or not s["total"]) and "kab" not in o["rentang"] and o["_akhir"][L] >= s["_akhir"][L] and o["satuan"] == s["satuan"] and {d["nama"] for d in s["dim"]} <= {d["nama"] for d in o["dim"]} for o in c)]
            c.sort(key=lambda s: (s["tabel"] != UTAMA.get(ind), not s["total"], s["nama"].startswith("3 sektor"), -s["_akhir"][L], "tahunan" not in s["nama"] or "triwulan" in s["nama"], -(s["rentang"][L][1] - s["rentang"][L][0])))
            for n, s in enumerate(c):
                s.setdefault("urut", {})[L] = n
            nama = [s["nama"] for s in c]
            if len(nama) > len(set(nama)):
                kembar.append((ind, L, [(s["nama"], s["tabel"]) for s in c]))
        for s in a:
            del s["_akhir"]
            s["rentang"] = {L: s["rentang"][L] for L in s.get("urut", {})}
            for d in s["dim"]:
                d["rentang"] = {L: x for L, x in d["rentang"].items() if L in s.get("urut", {})}
    assert not kembar, "nama pilihan kembar: " + "\n".join(map(str, kembar))
    per_ind = {i: [s for s in a if s.get("urut")] for i, a in per_ind.items()}

    for (i, tabel), nas in ACUAN.items():
        (s,), o = [s for s in per_ind[i] if s["tabel"] == tabel], next(s for s in per_ind[i] if s["tabel"] == nas)
        assert s["satuan"] == o["satuan"], (i, s["satuan"], o["satuan"])
        v = dict(zip(o["waktu"], json.load(open(os.path.join(KELUAR, "s", o["id"] + ".json")))[0]["9999"]))
        s["acuan"] = {"tabel": nas, "nilai": [v.get(w) or v.get(("Sep " if w in ("2012", "2013", "2014") else "Mar ") + w) for w in s["waktu"]]}  # kemiskinan kab/kota: 2012–2014 cocok dengan September, sejak 2015 dengan Maret
    assert set(ARAH) <= set(per_ind), set(ARAH) - set(per_ind)

    ind = [(k, n) for k, n in db.execute("SELECT kode, nama FROM indikator").fetchall()] + [(k, v[0]) for k, v in BARU.items()]
    assert {k for k, _ in ind} == set(per_ind) == set(KET), (set(k for k, _ in ind) ^ set(per_ind), set(per_ind) ^ set(KET))
    letak = {k: n for n, (k, _) in enumerate(ind)}
    tuj = json.load(open(os.path.join(HERE, "data", "tujuan_web.json"), encoding="utf-8"))
    kel = defaultdict(list)
    for g, k in db.execute("SELECT kelompok, indikator FROM indikator_kelompok ORDER BY kelompok, urutan").fetchall():
        kel[g].append(letak[k])
    for k, (_, gs) in BARU.items():
        for g in gs:
            kel[g].insert(0 if k == "pertumbuhan_ekonomi" else len(kel[g]), letak[k])
    for t in tuj:
        t["isi"] = kel[0 if t["no"] == "+" else int(t["no"])]
    pecah = pemekaran(dict(db.execute("SELECT nama, kode FROM wilayah WHERE tingkat = 'kabkota'").fetchall()),
                      dict(db.execute("SELECT wilayah, min(tahun) FROM data WHERE seri_id = (SELECT id FROM seri WHERE berkas = 'miskin_persen_kabkota') GROUP BY 1").fetchall()))
    assert {tuple(map(int, r)) for r in db.execute("SELECT induk, anak FROM pemekaran").fetchall()} <= {(a, b) for a, b, _ in pecah}
    for n, g in enumerate(tuj):
        g["gambar"] = gambar(g, n)
        for x in ("muka", "d", "d2", "t"):
            del g[x]
    kat = {"wilayah": dict(db.execute("SELECT kode, nama FROM wilayah ORDER BY kode").fetchall()), "pecah": pecah, "tujuan": tuj,
           "indikator": [{"kode": k, "nama": n, "ket": KET[k], "catatan": CATATAN.get(k, ""), "arah": ARAH.get(k, 0), "set": per_ind[k]} for k, n in ind]}
    json.dump(kat, open(os.path.join(KELUAR, "katalog.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    # peta: bentuk kab/kota (provinsi = gabungannya) dan bingkai tiap provinsi: daratan utama tiap kab/kota ditambah pulau yang cukup besar
    peta = json.load(open(os.path.join(HERE, "data", "geo", "peta_web.json")))
    cincin = defaultdict(list)
    for k, d in peta["kab"].items():
        for s in d.split("M")[1:]:
            n = [int(x) for x in re.findall(r"-?\d+", s)]
            x = y = 0
            xs, ys = [], []
            for a, b in zip(n[::2], n[1::2]):
                x, y = x + a, y + b
                xs.append(x), ys.append(y)
            cincin[k[:2] + "00"].append((k, (max(xs) - min(xs)) * (max(ys) - min(ys)), min(xs), min(ys), max(xs), max(ys)))
    kotak = {}
    for p, c in cincin.items():
        besar, utama = max(r[1] for r in c), defaultdict(int)
        for r in c:
            utama[r[0]] = max(utama[r[0]], r[1])
        c = [r for r in c if r[1] == utama[r[0]] or r[1] > besar * .15]
        kotak[p] = [min(r[2] for r in c), min(r[3] for r in c), max(r[4] for r in c), max(r[5] for r in c)]
    json.dump(dict(peta, kotak=kotak), open(os.path.join(KELUAR, "peta.json"), "w"), separators=(",", ":"))
    cek(db, kat, per_ind)
    print(f"{len(ind)} indikator, {sum(map(len, per_ind.values()))} pilihan data, {titik:,} angka")


def cek(db, kat, per_ind):
    """Baca balik berkasnya dan cocokkan dengan database."""
    ambil = lambda nid, d="": json.load(open(os.path.join(KELUAR, "s", nid + (f".{d}" if d else "") + ".json")))
    for a in per_ind.values():
        for s in a:
            assert s["total"] or s["dim"], s["id"]
            for d in ([""] if s["total"] else []) + [d["kode"] for d in s["dim"]]:
                assert os.path.exists(os.path.join(KELUAR, "s", s["id"] + (f".{d}" if d else "") + ".json"))
    n = 0
    for ind, w, th in db.execute("SELECT DISTINCT indikator, wilayah, tahun FROM data WHERE kategori = 'Total' AND daerah = 'Total' AND jenis_kelamin = 'Total' AND umur = 'Total' AND periode = 'TH' "
                                 "AND NOT starts_with(indikator, 'iklh_k') USING SAMPLE 20000 ROWS (reservoir, 7)").fetchall():
        nilai = {round(r[0], 4) for r in db.execute("SELECT nilai FROM data WHERE indikator = ? AND wilayah = ? AND tahun = ? AND periode = 'TH'", [ind, w, th]).fetchall()} if n < 1500 else None
        if nilai is None:
            break
        ada = [x for s in per_ind[ind] if s["total"] and str(th) in s["waktu"] for x in [CACHE.setdefault(s["id"], ambil(s["id"])[0]).get(w)] if x and x[s["waktu"].index(str(th))] is not None]
        for s in per_ind[ind]:
            if s["total"] and str(th) in s["waktu"] and w in CACHE[s["id"]]:
                v = CACHE[s["id"]][w][s["waktu"].index(str(th))]
                assert v is None or ind in JUMLAHKAN or any(abs(v - x) < 1e-3 for x in nilai) or s["nama"].startswith("Dihitung"), (ind, w, th, v, nilai)
        n += bool(ada)
    assert n > 1200, n
    print("cek OK:", n, "angka acak cocok dengan database")


CACHE = {}
if __name__ == "__main__":
    main()
