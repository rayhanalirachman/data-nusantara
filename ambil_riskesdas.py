"""Ekstrak semua tabel Riskesdas 2007/2010/2013/2018 ke CSV panjang. Memakai pembaca tabel dari ambil_ski_semua.py.
Jalankan: python3 -I ambil_riskesdas.py"""
import collections, csv, difflib, os, re, sys
import pymupdf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ambil_ski_semua as S

BUKU = os.path.join(S.DATA, "buku_kemenkes")
# nama buku: (berkas, tahun, tinggi footer)
BOOKS = {
    "riskesdas_2013_dalam_angka": ("riskesdas_2013_dalam_angka.pdf", 2013, 815),
    "riskesdas_2018_nasional": ("riskesdas_2018_nasional.pdf", 2018, 770),
    "riskesdas_2013_nasional": ("riskesdas_2013_nasional.pdf", 2013, 770),
    "riskesdas_2010_nasional": ("riskesdas_2010_nasional.pdf", 2010, 815),
    "riskesdas_2007_nasional": ("riskesdas_2007_nasional.pdf", 2007, 770),
}
CAPX = re.compile(r"^\s*Tabel\s*(\d+(?:\s*\.\s*\d+)+)\.?(?:\s+(?![a-z])(.*))?$")
# nama provinsi era 2007-2018 (belum ada Papua baru, Kalimantan Utara hanya 2018)
S.ALIAS_PROV.update({"nad": "aceh", "nanggroeacehdarussalam": "aceh", "irianjayabarat": "papuabarat", "irianjaya": "papua", "bangkabelitung": "kepbangkabelitung",
                     "kepbangkabelitung": "kepbangkabelitung", "diyogyakarta": "diyogyakarta", "yogyakarta": "diyogyakarta", "dkijakarta": "dkijakarta", "diaceh": "aceh", "ntb": "nusatenggarabarat", "ntt": "nusatenggaratimur", "malut": "malukuutara", "dki": "dkijakarta", "nanggroeacehd": "aceh", "sumsel": "sumateraselatan"})


_baris_asli = S.baris_halaman
CENTANG = set()                   # halaman dengan tanda centang (√) yang tidak diambil


def baris_halaman(pg):
    """angka bertanda persen ("10,2%") dibaca sebagai angka; tanda % cukup lewat judul kolom"""
    L = _baris_asli(pg)
    for l in L:
        if any(w[4] == "√" for w in l["w"]): CENTANG.add(pg.number if hasattr(pg, "number") else pg.pg.number)
        l["w"] = [w for w in l["w"] if w[4] != "√"]
        l["w"] = [(*w[:4], w[4][:-1], *w[5:]) if re.fullmatch(r"\d[\d.,]*%", w[4]) else w for w in l["w"]]
        l["t"] = " ".join(w[4] for w in l["w"])
    return L


S.baris_halaman = baris_halaman
_ke_angka = S.ke_angka


def ke_angka(t, titik):
    """'1.027.763' (dua titik ribuan atau lebih) selalu bilangan bulat"""
    if re.fullmatch(r"\d{1,3}(\.\d{3}){2,}", t.strip()): return float(t.replace(".", ""))
    return _ke_angka(t, titik)


S.ke_angka = ke_angka
_kode_asli = S.kode_prov


def kode_prov(nama, prov):
    """ejaan salah di buku (Sumsel, Nusa Tenggra Barat, Tanggara ...): cocokkan mendekati, hanya untuk nama panjang"""
    k = _kode_asli(nama, prov)
    n = S.rapi(nama).replace("sumatra", "sumatera")
    if k is None and len(n) >= 6 and n not in ("total", "indonesia"):
        c = difflib.get_close_matches(n, list(prov) + list(S.ALIAS_PROV), 1, 0.88)
        if c: k = prov.get(S.ALIAS_PROV.get(c[0], c[0]))
    if k is None and n == "sumsel": k = prov.get("sumateraselatan")
    return k


S.kode_prov = kode_prov


class Putar:
    """halaman yang diputar (2007: tabel lebar) dibaca dalam bidang tampilan, supaya baris tetap horizontal"""
    def __init__(self, pg): self.pg = pg; self.m = pg.rotation_matrix; self.rect = pg.rect * self.m; self.rotation = 0

    def _r(self, b): return tuple(pymupdf.Rect(b) * self.m)

    def get_drawings(self):
        out = []
        for d in self.pg.get_drawings():
            d = dict(d); d["rect"] = pymupdf.Rect(d["rect"]) * self.m; d["rect"].normalize(); out.append(d)
        return out

    def get_text(self, kind="text", **kw):
        if kind == "words":
            return [(*self._r(w[:4]), *w[4:]) for w in self.pg.get_text("words")]
        if kind == "dict":
            dd = self.pg.get_text("dict")
            for b in dd["blocks"]:
                b["bbox"] = self._r(b["bbox"])
                for l in b.get("lines", []):
                    l["bbox"] = self._r(l["bbox"]); a, c = l["dir"]; l["dir"] = (a * self.m.a + c * self.m.c, a * self.m.b + c * self.m.d)
                    for sp in l["spans"]: sp["bbox"] = self._r(sp["bbox"])
            return dd
        return self.pg.get_text(kind, **kw)


def blok_halaman(pg):
    L = S.baris_halaman(pg); R = S.garis_halaman(pg)
    caps = []
    for l in L:
        m = CAPX.match(l["t"])
        if m and any(0 < r[0] - l["y"] < 90 for r in R): caps.append((l["y"], re.sub(r"\s", "", m[1]), m[2] or ""))
    out = []
    for k, (y, no, rest) in enumerate(caps):
        y1 = caps[k + 1][0] - 1 if k + 1 < len(caps) else 9999
        rr = [r for r in R if y < r[0] < y1]
        ll = [l for l in L if y <= l["y"] <= y1]
        at = S.aturan_tabel(rr); top = next((r[0] for r in at), None)
        if at:                                            # kalimat narasi di bawah garis penutup bukan isi tabel
            ll = [l for l in ll if not (l["y"] > at[-1][0] + 3 and sum(bool(re.fullmatch(r"[A-Za-z]{3,}[,.]?", w[4])) for w in l["w"]) >= 5)]
        judul = S.tidy(" ".join(l["t"] for l in ll if top and l["y"] < top))
        out.append(dict(no=no, judul=re.sub(r"^\s*Tabel\s*\d+(?:\s*\.\s*\d+)+\.?\s*", "", judul), rules=rr, lines=ll, y0=y))
    return out


def baca_buku(nama, hal=None):
    berkas, tahun, bawah = BOOKS[nama]
    S.BAWAH = bawah
    doc = pymupdf.open(os.path.join(BUKU, berkas)); prov, kab = S.wilayah_peta()
    semua, tabel = [], []
    for p in (hal or range(1, len(doc) + 1)):
        pg = doc[p - 1]
        if pg.rotation: pg = Putar(pg); S.BAWAH = pg.rect.height - 22
        else: S.BAWAH = bawah
        try: blok = blok_halaman(pg)
        except Exception as e: tabel.append(dict(tabel="?", judul=f"halaman {p}", bab="", halaman_awal=p, halaman_akhir=p, jenis_baris="lainnya", jumlah_kolom=0, jumlah_angka=0, status="perlu_dicek", catatan=[f"galat baca halaman: {e}"])); continue
        for bk in blok:
            try: info, rows, _ = S.proses_tabel(bk, p, prov, kab)
            except Exception as e:
                info, rows = dict(tabel=bk["no"], judul=bk["judul"], bab=bk["no"].split(".")[0], halaman_awal=p, halaman_akhir=p, jenis_baris="lainnya", jumlah_kolom=0, jumlah_angka=0, status="perlu_dicek", catatan=[f"galat: {e!r}"]), []
            n = "; ".join(info["catatan"])
            if info["status"] == "perlu_dicek" and info.get("sisa_token", 1) == 0 and rows and re.search(r"sel tidak terbaca", n) and not re.search(r"gagal|galat|salah cetak|token angka", n):
                # semua token angka sudah masuk; sel yang gagal dibaca hanya teks (pecahan judul bagian yang terpotong)
                info["status"] = "ok"; info["catatan"].append("sel tak terbaca hanya berisi teks tanpa angka (pecahan judul bagian), dibuang")
            if p in CENTANG: info["catatan"].append("tanda centang (√) pada kolom Akut/Kronis tidak diambil")
            info["buku"], info["tahun"] = nama, tahun
            semua += [[nama, tahun] + r for r in rows]; tabel.append(info)
    return semua, tabel


TH = re.compile(r"\b(2007|2010|2013|2018)\b")
KOLOM = "tabel halaman_pdf kelompok_baris baris kode_wilayah kolom ukuran nilai batas_bawah batas_atas tanda teks_asli".split()
KOLT = "tabel judul bab halaman_awal halaman_akhir jenis_baris jumlah_kolom jumlah_angka status".split()
NPROV = {2018: 34}                    # 2007-2013: 33 provinsi (tanpa Kalimantan Utara); tak ada provinsi Papua baru
CATAT_PAPUA = "kode 9100 (Papua Barat) dan 9400 (Papua) = provinsi sebelum pemekaran"


def cek_prov(nama, tahun, info, rows):
    """semua provinsi ada? (33, atau 34 pada 2018); kode Papua = pra-pemekaran"""
    if info["jenis_baris"] != "Provinsi" or not rows: return
    kode = {r[4] for r in rows if r[2] == "Provinsi"} - {""}
    info["catatan"].append(CATAT_PAPUA)
    if len(kode) != NPROV.get(tahun, 33) or any(r[4] == "" for r in rows if r[2] == "Provinsi"):
        info["catatan"].append(f"provinsi {len(kode)} kode dari {NPROV.get(tahun, 33)} diharapkan")
        info["prov_kurang"] = True


def kerjakan():
    semua, tabel, lap = [], [], {}
    for nm in BOOKS:
        s, t = baca_buku(nm)
        by = collections.defaultdict(list); lap[nm] = collections.defaultdict(list)
        for r in s: by[r[2]].append(r[2:])
        for info in t:
            rows = by.get(info["tabel"], [])
            if rows:
                S.periksa(info, rows, lap[nm]); cek_prov(nm, info["tahun"], info, rows)
        # tabel bersambung ("(Lanjutan)") jadi satu entri; nomor kembar dengan judul beda dibiarkan terpisah
        gabung = {}
        for info in [x for x in t if x["jenis_baris"] != "grafik"]:
            k = (info["tabel"], re.sub(r"^\(lanjutan\)\s*", "", info["judul"], flags=re.I).lower())
            if k in gabung:
                a = gabung[k]; a["halaman_akhir"] = max(a["halaman_akhir"], info["halaman_akhir"]); a["jumlah_angka"] += info["jumlah_angka"]
                if info["status"] != "ok": a["status"] = "perlu_dicek"
                a["catatan"] += [c for c in info["catatan"] if c not in a["catatan"]] + ["tabel bersambung ke halaman berikutnya"]; t.remove(info)
            else: gabung[k] = info
        # kolom "persen" yang berisi nilai >100 pasti cacah (N), bukan persen
        kol = collections.defaultdict(list)
        for r in s:
            if r[8] == "persen" and r[9] != "": kol[(r[2], r[7])].append(r)
        for (tb, kl), rs in kol.items():
            if sum(r[9] > 100 for r in rs) >= 0.3 * len(rs):
                for r in rs: r[8] = "n_tertimbang" if re.search(r"\bN\b|jumlah|cacah|sampel", kl, re.I) else "angka"
                for info in t:
                    if info["tabel"] == tb: info["catatan"].append("kolom berisi nilai >100 dibaca sebagai cacah, bukan persen: " + kl[-40:])
        kolom_int = collections.defaultdict(list)
        for r in s:
            if r[8] in ("angka", "n_tertimbang"): kolom_int[(r[2], r[7])].append(r)
        for rs in kolom_int.values():
            polos = sum(bool(re.fullmatch(r"\d+\*{0,3}", r[13].strip())) for r in rs)
            if polos >= 0.5 * len(rs):                    # kolom cacah: "13,972" = 13972 (koma sebagai pemisah ribuan)
                for r in rs:
                    if re.fullmatch(r"\d{1,3},\d{3}\*{0,3}", r[13].strip()):
                        r[9] = float(r[13].strip().replace(",", "").rstrip("*")); r[12] = (r[12] + "; " if r[12] else "") + "pemisah ribuan tercetak koma"
        kosong = collections.defaultdict(set)             # >=2 kolom tanpa nama (hanya "%") = judul kolom bertingkat tidak terbaca
        for r in s:
            if not re.sub(r"\(kolom ke-\d+\)|[()%|\s]", "", r[7]): kosong[r[2]].add(r[7])
        for info in t:
            if len(kosong.get(info["tabel"], ())) >= 2 and info["jenis_baris"] != "grafik":
                info["status"] = "perlu_dicek"; info["catatan"].append("judul beberapa kolom tidak terbaca (hanya '%'); nilai benar tetapi nama kolom hilang")
        tl = collections.defaultdict(set); tb_all = collections.defaultdict(set)
        for r in s:
            tb_all[r[2]].add((r[4], r[5]))
            if r[5].startswith("(tanpa label"): tl[r[2]].add((r[4], r[5]))
        for info in t:
            if info["jenis_baris"] != "grafik" and len(tl.get(info["tabel"], ())) > 0.3 * max(1, len(tb_all.get(info["tabel"], ()))):
                info["status"] = "perlu_dicek"; info["catatan"].append("kolom label tidak terdeteksi: banyak baris tanpa label (label terbaca sebagai data)")
        for r in s:                                       # tahun pembanding yang tercetak di judul kolom
            m = TH.findall(r[7])
            if m and int(m[0]) != r[1]: r[1] = int(m[0])
        for no, (hal, j) in grafik(nm).items():
            t.append(dict(tabel="Gambar " + no, judul=j, bab=no.split(".")[0], halaman_awal=hal, halaman_akhir=hal, jenis_baris="grafik", jumlah_kolom=0, jumlah_angka=0,
                          status="perlu_dicek", catatan=["grafik: nilai tidak diekstrak (tidak dipasangkan otomatis; tinggi batang tidak dipakai)"], buku=nm, tahun=BOOKS[nm][1]))
        semua += s; tabel += t
    return semua, tabel, lap


def daftar_isi(nama):
    """daftar tabel buku itu sendiri: {nomor: judul} dari halaman daftar tabel di 45 halaman pertama"""
    doc = pymupdf.open(os.path.join(BUKU, BOOKS[nama][0])); ent = []; cur = None
    for i in range(min(45, len(doc))):
        t = doc[i].get_text("text", sort=True)
        if len(re.findall(r"^\s*Tabel\s+\d+[\d. ]*", t, re.M)) < 5 or len(re.findall(r"\.{4,}|…|\s\d{1,3}\s*$", t, re.M)) < 5: continue
        for l in t.split("\n"):
            m = re.match(r"\s*Tabel\s+(\d+(?:\s*\.\s*\d+)+)\.?\s+(.*)", l)
            if m: cur = [re.sub(r"\s", "", m[1]), m[2]]; ent.append(cur)
            elif cur and l.strip() and not re.fullmatch(r"\s*(\d+|[ivxl]+)\s*", l): cur[1] += " " + l.strip()
    return {no: S.tidy(j) for no, j in ent}


def grafik(nama):
    """judul 'Gambar x.y' di badan buku: tidak diekstrak (nilai tak dipasangkan otomatis), dicatat perlu_dicek"""
    doc = pymupdf.open(os.path.join(BUKU, BOOKS[nama][0])); out = {}
    for i in range(45, len(doc)):
        for l in doc[i].get_text("text", sort=True).split("\n"):
            m = re.match(r"\s*(?:Gambar|Grafik)\s+(\d+(?:\s*\.\s*\d+)+)\.?\s*(?![a-z])(.*)", l)
            if m and re.sub(r"\s", "", m[1]) not in out: out[re.sub(r"\s", "", m[1])] = (i + 1, S.tidy(m[2]))
    return out


def tulis(semua, tabel):
    with open(os.path.join(S.DATA, "riskesdas_semua.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["buku", "tahun"] + KOLOM); w.writerows(semua)
    with open(os.path.join(S.DATA, "riskesdas_tabel.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["buku", "tahun"] + KOLT + ["catatan"])
        for t in tabel: w.writerow([t["buku"], t["tahun"]] + [t[k] for k in KOLT] + ["; ".join(t["catatan"])])


if __name__ == "__main__":
    semua, tabel, lap = kerjakan(); tulis(semua, tabel)
    for nm in BOOKS:
        t = [x for x in tabel if x["buku"] == nm]
        print(nm, len(t), "tabel", sum(1 for r in semua if r[0] == nm), "baris", dict(collections.Counter(x["status"] for x in t)))
    for nm, l in lap.items():
        print(nm, {k: len(v) for k, v in l.items()})
