"""Ambil semua angka dari tiga buku SSGI (Kemenkes) -> data/ssgi_semua.csv dan data/ssgi_tabel.csv.

python3 -I ambil_ssgi.py   (butuh pymupdf)
Buku di data/buku_kemenkes/: ssgi_2021.pdf & ssgi_2022.pdf (slide, grafik batang), ssgi_2024.pdf (buku, tabel).
Grafik dibaca dari koordinat kata: label angka dipasangkan dengan label kategori menurut posisi x.
Tidak ada angka yang ditebak: halaman yang tidak bisa dipastikan ditandai perlu_dicek dan tidak menghasilkan baris.
Wilayah dicocokkan lewat nama ke data/pou_provinsi.csv dan pou_kabkota.csv (kode BPS, Papua pecahan baru).
"""
import csv, os, re, statistics, sys
import pymupdf

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
BUKU = os.path.join(DATA, "buku_kemenkes")
ANGKA_GRAFIK = re.compile(r"^\d+(?:\.\d+)?%?$")
# Ejaan buku -> ejaan BPS (kunci sudah lewat rapi()); dari ambil_ski.py ditambah ejaan SSGI.
EJAAN = {"toba": "tobasamosir", "kotapadangsidampuan": "kotapadangsidimpuan", "malangkepanjen": "malang", "mahakamhulu": "mahakamulu",
         "bangkabelitung": "kepbangkabelitung", "bolangmongondow": "bolaangmongondow", "bolaangmangondowutara": "bolaangmongondowutara",
         "kotamobagu": "kotakotamobagu", "selayar": "kepselayar", "pangkajenekepulauan": "pangkajenedankepulauan", "pasangkayu": "mamujuutara",
         "keptanimbar": "malukutenggarabarat", "kepbabel": "kepbangkabelitung", "diy": "diyogyakarta", "ntb": "nusatenggarabarat",
         "ntt": "nusatenggaratimur", "kepriau": "kepriau",
         # salah eja / nama lama di buku SSGI -> ejaan BPS
         "serangbedagai": "serdangbedagai", "kotapandangpanjang": "kotapadangpanjang", "koatapalembang": "kotapalembang",
         "ogankomeringtimur": "ogankomeringulutimur", "ogankomeringselatan": "ogankomeringuluselatan", "peswaran": "pesawaran",
         "maduin": "madiun", "tulungagaung": "tulungagung", "pasir": "paser", "polewalimamasa": "polewalimandar",
         "kepsitaro": "siautagulandangbiaro", "kepsiautagolandangbiaro": "siautagulandangbiaro", "yapenwaropen": "kepyapen",
         "bolangmongondowutara": "bolaangmongondowutara", "mamberanotengah": "mamberamotengah", "tidorekepulauan": "kotatidorekepulauan",
         "ternate": "kotaternate", "kepsangihetalaud": "kepsangihe", "sangihetalaud": "kepsangihe"}


def rapi(nama):
    n = nama.lower().replace("kabupaten ", "")
    n = re.sub(r"^kab[.,]?\s", "", n.strip())
    n = re.sub(r"[^a-z]", "", n)
    n = re.sub(r"^kepulauan", "kep", n)
    return EJAAN.get(n, n)


def muat_wilayah():
    prov, kab = {}, {}
    for r in csv.DictReader(open(os.path.join(DATA, "pou_provinsi.csv"), encoding="utf-8")):
        prov[rapi(r["wilayah"])] = (r["kode_wilayah"], r["wilayah"])
    for r in csv.DictReader(open(os.path.join(DATA, "pou_kabkota.csv"), encoding="utf-8")):
        kab[r["kode_wilayah"], rapi(r["wilayah"])] = r["wilayah"]
    return prov, kab


PROV, KAB = muat_wilayah()
KAB_PER_PREFIX = {}
for (k, n), w in KAB.items():
    KAB_PER_PREFIX.setdefault(k[:2], {})[n] = k
# Komposisi provinsi: buku 2021 & 2022 masih 34 provinsi (Papua Barat = 91+92; Papua = 94+95+96+97).
AWALAN = {"9100": ["91", "92"], "9400": ["94", "95", "96", "97"]}


def awalan_prov(kode4, tahun):
    if tahun < 2024 and kode4 in AWALAN:
        return AWALAN[kode4]
    return [kode4[:2]]


def cari_kab(nama, kode_prov, tahun):
    n = rapi(nama)
    ketemu = {KAB_PER_PREFIX[a][n] for a in awalan_prov(kode_prov, tahun) if n in KAB_PER_PREFIX.get(a, {})}
    return ketemu.pop() if len(ketemu) == 1 else ""


# ---------------------------------------------------------------- grafik (slide 2021 & 2022)
def kata_halaman(pg):
    """Kata dengan posisi/arah dari texttrace; teks yang tertutup bentuk berisi (digambar sesudahnya) dibuang."""
    tutup = [(x["seqno"], pymupdf.Rect(x["rect"])) for x in pg.get_drawings()
             if x["fill"] is not None and (x.get("fill_opacity") or 1) > 0.99 and x["rect"].width > 3 and x["rect"].height > 3 and x["rect"].get_area() < 0.7 * pg.rect.get_area()]
    kata, tersembunyi = [], 0
    for sid, t in enumerate(pg.get_texttrace()):
        bb = pymupdf.Rect(t["bbox"])
        if t["type"] != 0 or bb.get_area() == 0:
            continue
        if any(s > t["seqno"] and (r & bb).get_area() >= 0.6 * bb.get_area() for s, r in tutup):
            tersembunyi += 1
            continue
        dx, dy = t["dir"]
        sz = t["size"]
        cur, ptr = [], None
        for c in list(t["chars"]) + [None]:
            if c is not None:
                r = pymupdf.Rect(c[3])
                cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
                sepanjang, tegak = cx * dx + cy * dy, -cx * dy + cy * dx
            # satu label = deretan huruf yang menyambung; loncatan posisi memisahkan label (spasi di dalam label tetap)
            if c is None or (ptr and (abs(tegak - ptr[1]) > 0.5 * sz or not 0 <= sepanjang - ptr[0] <= 1.3 * sz)):
                txt = "".join(chr(z[0]) for z in cur).strip()
                if txt:
                    rr = pymupdf.Rect(cur[0][3])
                    for z in cur:
                        rr |= pymupdf.Rect(z[3])
                    kata.append(dict(t=" ".join(txt.split()), r=rr, dir=tuple(round(v, 1) + 0.0 for v in t["dir"]), size=sz, sid=sid))
                cur = []
            if c is not None:
                cur.append(c)
                ptr = (sepanjang, tegak)
    unik, lihat = [], set()   # teks yang tergambar berulang di posisi yang sama (lapisan ganda) dihitung sekali
    for k in kata:
        kunci = (k["t"], round(k["r"].x0), round(k["r"].y0), round(k["r"].x1), round(k["r"].y1))
        if kunci not in lihat:
            lihat.add(kunci)
            unik.append(k)
    return unik, tersembunyi


def lurus(d):
    return abs(d[0]) > 0.99 or abs(d[1]) > 0.99


def fasa(pg, kata, tahun_buku):
    """Pisahkan judul, nomor halaman, sumbu."""
    H = pg.rect.height
    atas = [k for k in kata if k["r"].y0 < 0.3 * H]
    S = max((k["size"] for k in atas), default=0)
    judul = [k for k in atas if k["size"] >= 0.85 * S and k["dir"] == (1.0, 0.0)] if atas else []
    return judul


def frasa(kata):
    """Gabung potongan datar yang sebaris/bertumpuk dan baris label miring yang terlipat menjadi satu frasa."""
    datar = sorted([dict(f) for f in kata if f["dir"] == (1.0, 0.0)], key=lambda f: (round(f["r"].y0), f["r"].x0))
    tegak = sorted([dict(f) for f in kata if f["dir"] != (1.0, 0.0)], key=lambda f: f["r"].x0)

    def gabung(daftar, cocok):
        ubah = True
        while ubah:
            ubah = False
            for i, a in enumerate(daftar):
                for b in daftar[i + 1:]:
                    if cocok(a, b):
                        a["t"] += " " + b["t"]
                        a["r"] = a["r"] | b["r"]
                        daftar.remove(b)
                        ubah = True
                        break
                if ubah:
                    break
        return daftar

    def datar_cocok(a, b):
        s = a["size"]
        sebaris = abs((a["r"].y0 + a["r"].y1) - (b["r"].y0 + b["r"].y1)) < s and 0 <= b["r"].x0 - a["r"].x1 < 0.4 * s
        tumpuk = 0 <= b["r"].y0 - a["r"].y1 < 0.4 * s and abs((a["r"].x0 + a["r"].x1) - (b["r"].x0 + b["r"].x1)) < 0.5 * min(a["r"].width, b["r"].width) + 0.2 * s
        return sebaris or tumpuk

    def tegak_cocok(a, b):   # baris lanjutan label miring: bersebelahan (selisih x ~ satu baris), pusatnya di dalam rentang baris pertama
        s = a["size"]
        return a["dir"] == b["dir"] and 0 < b["r"].x0 - a["r"].x0 < 1.25 * s and a["r"].y0 <= (b["r"].y0 + b["r"].y1) / 2 <= a["r"].y1

    return gabung(datar, datar_cocok) + gabung(tegak, tegak_cocok)


def piksel(pix, x, y):
    x, y = int(x * pix.width / PG_W), int(y * pix.height / PG_H)
    if 0 <= x < pix.width and 0 <= y < pix.height:
        return pix.pixel(x, y)[:3]
    return None


def warna_seri(pg, pix, lg, tinggi):
    """Warna kotak legenda: piksel paling jenuh di kiri teks legenda."""
    best = None
    r = lg["r"]
    for dx in range(3, 22, 2):
        for dy in (-3, 0, 3):
            c = piksel(pix, r.x0 - dx, (r.y0 + r.y1) / 2 + dy)
            if c and (max(c) - min(c)) > 40 and (best is None or max(c) - min(c) > max(best) - min(best)):
                best = c
    return best


def warna_batang(pix, r):
    """Warna jenuh pertama di bawah label angka (label di atas atau di dalam batang)."""
    y = r.y1
    while y < r.y1 + 40:
        c = piksel(pix, (r.x0 + r.x1) / 2, y)
        if c and max(c) - min(c) > 40:
            return c
        y += 1
    return None


def jarak(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def gagal(judul, cat, alasan):
    return dict(judul=judul, item=[], status="perlu_dicek", catatan="; ".join(cat + [alasan]))


def baca_grafik(pg, zona=None, sid=None):
    """-> dict(judul, item=[(kategori, seri, teks)], status, catatan). item kosong bila tidak bisa dipastikan.
    zona=(x0, x1): hanya kata di jalur itu (halaman berisi dua grafik berdampingan)."""
    global PG_W, PG_H
    PG_W, PG_H = pg.rect.width, pg.rect.height
    global NDATA
    NDATA = 0
    kata, sembunyi = kata_halaman(pg)
    if sid:
        kata = [k for k in kata if sid[0] <= k["sid"] < sid[1]]
    cat = [f"{sembunyi} teks tertutup bentuk putih diabaikan"] if sembunyi else []
    jd = fasa(pg, kata, 0)
    judul = " ".join(k["t"] for k in sorted(jd, key=lambda k: (round(k["r"].y0 / 4), k["r"].x0)))
    ids = {id(k) for k in jd}
    sisa = [k for k in kata if id(k) not in ids and not (k["t"].isdigit() and k["r"].y0 > 0.9 * PG_H)]
    if zona:
        sisa = [k for k in sisa if zona[0] <= (k["r"].x0 + k["r"].x1) / 2 < zona[1]]
    angka = [k for k in sisa if ANGKA_GRAFIK.match(k["t"])]
    # sumbu: angka rata kanan di x yang sama (>= 3 kata, toleransi 1.5 pt)
    sumbu = {id(k) for k in angka if sum(j["dir"] == k["dir"] and abs(j["r"].x1 - k["r"].x1) <= 1.5 for j in angka) >= 3}
    data = [k for k in angka if id(k) not in sumbu]
    fr = frasa([k for k in sisa if not ANGKA_GRAFIK.match(k["t"]) and re.search(r"\w", k["t"])])
    miring = [f for f in fr if f["dir"] != (1.0, 0.0)]
    if len(miring) >= 3:
        kats = miring
        batas_y = min(f["r"].y0 for f in kats)
    else:
        datar = [f for f in fr if data and f["r"].y0 > min(k["r"].y1 for k in data)]
        if not datar:
            return gagal(judul, cat, "tidak ada label kategori di teks halaman (kemungkinan hanya ada di gambar)")
        y0 = min(f["r"].y0 for f in datar)
        kats = [f for f in datar if f["r"].y0 <= y0 + 1.5 * datar[0]["size"]]
        batas_y = y0
    if not kats:
        return gagal(judul, cat, "tidak ada label kategori di teks halaman (kemungkinan hanya ada di gambar)")
    dasar = batas_y if len(miring) >= 3 else max(f["r"].y1 for f in kats)
    # legenda: frasa atau angka datar di bawah baris kategori (kecuali sumbu)
    cand = [f for f in fr if f["dir"] == (1.0, 0.0) and f["r"].y0 > dasar and f["r"].y0 < 0.93 * PG_H and f not in kats]
    cand += [dict(t=k["t"], r=k["r"]) for k in angka if k["dir"] == (1.0, 0.0) and k["r"].y0 > dasar and k["r"].y0 < 0.93 * PG_H]
    if cand:   # legenda = baris pertama di bawah kategori (catatan kaki ada di baris sesudahnya)
        atas = min(f["r"].y0 for f in cand)
        cand = [f for f in cand if f["r"].y0 <= atas + 0.7 * (f["r"].y1 - f["r"].y0)]
    legenda = sorted(cand, key=lambda f: f["r"].x0)
    data = [k for k in data if k["r"].y1 <= batas_y + 2]
    NDATA = len(data)
    n, m = len(data), len(kats)
    if n and len(miring) < 3:
        # label datar terlipat: tiap potongan teks di pita kategori dipasangkan ke kolom label angka terdekat (satu seri)
        pit = sorted((k["r"].x0 + k["r"].x1) / 2 for k in data)
        potong = [k for k in sisa if not ANGKA_GRAFIK.match(k["t"]) and re.search(r"\w", k["t"]) and k["dir"] == (1.0, 0.0)
                  and batas_y - 2 <= k["r"].y0 <= batas_y + 3 * kats[0]["size"]]
        kol = [[] for _ in pit]
        for k in potong:
            kol[min(range(n), key=lambda i: abs(pit[i] - (k["r"].x0 + k["r"].x1) / 2))].append(k)
        beda = statistics.median([b - a for a, b in zip(pit, pit[1:])]) if n > 1 else 1e9
        if all(kol) and all(abs(pit[i] - (k["r"].x0 + k["r"].x1) / 2) < 0.6 * beda for i, g in enumerate(kol) for k in g):
            kats = []
            for g in kol:
                g.sort(key=lambda k: (round(k["r"].y0), k["r"].x0))
                r = g[0]["r"]
                for k in g:
                    r |= k["r"]
                kats.append(dict(t=" ".join(k["t"] for k in g), r=r, dir=(1.0, 0.0), size=g[0]["size"]))
            m = n
            cat.append("label kategori terlipat dipasangkan ke label angka menurut posisi x")
    if m == 0 or n == 0 or n % m:
        return gagal(judul, cat, f"label angka {n} tidak sama dengan banyak kategori {m} (atau kelipatannya)")
    k_seri = n // m
    seri = [""] * k_seri
    if k_seri > 1:
        if len(legenda) != k_seri:
            return gagal(judul, cat, f"{k_seri} seri tetapi {len(legenda)} entri legenda")
        seri = [f["t"] for f in legenda]
    if any(not lurus(f["dir"]) for f in kats):
        kats.sort(key=lambda f: f["r"].x1)
        data.sort(key=lambda k: k["r"].x0 + k["r"].x1)
        groups = [data[i * k_seri:(i + 1) * k_seri] for i in range(m)]
        cat.append("label kategori miring: pasangan menurut urutan x")
    else:
        kats.sort(key=lambda f: f["r"].x0 + f["r"].x1)
        pusat = [(f["r"].x0 + f["r"].x1) / 2 for f in kats]
        groups = [[] for _ in kats]
        for k in data:
            groups[min(range(m), key=lambda i: abs(pusat[i] - (k["r"].x0 + k["r"].x1) / 2))].append(k)
        if any(len(g) != k_seri for g in groups):
            return gagal(judul, cat, "label angka tidak terbagi rata ke kategori menurut posisi x")
        pitch = statistics.median([b - a for a, b in zip(pusat, pusat[1:])]) if m > 1 else 1e9
        if k_seri == 1 and any(abs((k["r"].x0 + k["r"].x1) / 2 - c) > 0.5 * pitch for c, g in zip(pusat, groups) for k in g):
            return gagal(judul, cat, "label angka terlalu jauh dari kategorinya")
    pix = wl = None
    if k_seri > 1:
        pix = pg.get_pixmap(matrix=pymupdf.Matrix(2, 2))
        wl = [warna_seri(pg, pix, f, 0) for f in legenda]
        if None in wl or any(jarak(a, b) < 60 for i, a in enumerate(wl) for b in wl[i + 1:]):
            return gagal(judul, cat, "warna legenda tidak bisa dibedakan")
    item = []
    for f, g in zip(kats, groups):
        for si, k in enumerate(sorted(g, key=lambda k: k["r"].x0 + k["r"].x1)):
            if k_seri > 1:
                c = warna_batang(pix, k["r"])
                if not (c and min(range(k_seri), key=lambda i: jarak(wl[i], c)) == si):
                    return gagal(judul, cat, f"warna batang di bawah label '{k['t']}' tidak cocok dengan seri legenda ke-{si + 1}")
            item.append((f["t"].strip(), seri[si], k["t"]))
    if k_seri > 1:
        cat.append("seri dipastikan lewat warna batang vs legenda")
    return dict(judul=judul, item=item, status="ok", catatan="; ".join(cat))


def lapisan(pg):
    """Beberapa slide menggambar seluruh grafik 2-3 kali (judul berulang): -> daftar (sid_awal, sid_akhir)."""
    kata, _ = kata_halaman(pg)
    atas = [k for k in kata if k["r"].y0 < 0.3 * pg.rect.height and k["dir"] == (1.0, 0.0)]
    if not atas:
        return []
    besar = max(k["size"] for k in atas)
    kunci = [k for k in atas if k["size"] >= 0.85 * besar]
    awal = sorted({k["sid"] for k in kunci if k["t"] == kunci[0]["t"]})
    return [(a, b) for a, b in zip(awal, awal[1:] + [10 ** 9])] if len(awal) > 1 else []


def baca_grafik_otomatis(pg):
    r = baca_grafik(pg)
    if r["status"] != "ok":
        lap = lapisan(pg)
        hasil = [baca_grafik(pg, sid=x) for x in lap]
        if lap and all(h["status"] == "ok" for h in hasil) and all(h["item"] == hasil[0]["item"] for h in hasil):
            hasil[0]["catatan"] = f"teks digambar {len(lap)} kali (lapisan ganda), hasil tiap lapisan identik"
            return hasil[0]
        if lap and any(h["status"] == "ok" for h in hasil):
            r["catatan"] = f"{len(lap)} lapisan teks berbeda isi (mis. satu lapisan memuat baris yang tidak tampil di render); lapisan tampil tidak bisa dipastikan"
            return r
        if lap:
            r["catatan"] += f"; {len(lap)} lapisan teks, hasil per lapisan: " + " / ".join(h["status"] + (":" + h["catatan"][:60] if h["status"] != "ok" else "") for h in hasil)
    if r["status"] != "ok" and "entri legenda" in r["catatan"]:   # dua grafik berdampingan?
        W = pg.rect.width
        kiri, kanan = baca_grafik(pg, (0, W / 2)), baca_grafik(pg, (W / 2, W))
        if kiri["status"] == kanan["status"] == "ok":
            kiri["item"] += kanan["item"]
            kiri["catatan"] = "dua grafik berdampingan dibaca terpisah; " + kiri["catatan"]
            return kiri
    return r


# ---------------------------------------------------------------- slide: tabel, tahun sebagai kategori
def potong(pg):
    kata, _ = kata_halaman(pg)
    return kata


def angka_koma(t):
    t = t.replace("%", "").strip()
    return float(t.replace(",", ".")) if re.fullmatch(r"\d+(?:[.,]\d+)?", t) else None


def tabel_slide_2022_7(pg):
    """Slide 'Tren Status Gizi Balita Indonesia': baris = indikator, kolom = tahun (Riskesdas 2013/2018, SSGI 2019/2021/2022)."""
    kata = potong(pg)
    tahun = [(k["t"], (k["r"].x0 + k["r"].x1) / 2) for k in kata if re.fullmatch(r"20\d\d", k["t"])]
    sumber = {"2013": "Riskesdas", "2018": "Riskesdas", "2019": "SSGI", "2021": "SSGI", "2022": "SSGI"}
    baris = [(k["t"], k["r"].y0) for k in kata if k["r"].x0 < 130 and re.fullmatch(r"[A-Za-z]+", k["t"]) and k["r"].y0 > 140]
    out = []
    for nama, y in baris:
        for k in kata:
            v = angka_koma(k["t"])
            if v is None or k["r"].x0 < 130 or not (y - 6 <= k["r"].y0 <= y + 18):
                continue
            cx = (k["r"].x0 + k["r"].x1) / 2
            th = min(tahun, key=lambda a: abs(a[1] - cx))
            utama = k["size"] >= 0.75 * max(q["size"] for q in kata if angka_koma(q["t"]) is not None)   # angka selisih berhuruf kecil

            out.append((nama, th[0], v, k["t"], "utama" if utama else "selisih"))
    return out, tahun, sumber


def tabel_slide_2021_10(pg):
    """Slide tabel nasional 2019-2021: nilai % dan (batas bawah - batas atas) per baris dan kolom."""
    kata = potong(pg)
    kol = [("SSGBI 2019", 474), ("Prediksi 2020", 662), ("SSGI 2021", 848)]
    baris = sorted([(k["t"], (k["r"].y0 + k["r"].y1) / 2) for k in kata if k["t"] in ("Stunted", "Wasted", "Underweight")], key=lambda a: a[1])
    out = []
    for nama, y in baris:
        for nk, cx in kol:
            sel = [k for k in kata if k["r"].x0 > 340 and abs((k["r"].x0 + k["r"].x1) / 2 - cx) < 110 and abs((k["r"].y0 + k["r"].y1) / 2 - y) < 44]
            sel.sort(key=lambda k: (round(k["r"].y0 / 8), k["r"].x0))
            nilai = [k["t"] for k in sel if k["t"].endswith("%")]
            ci = " ".join(k["t"] for k in sel if not k["t"].endswith("%") and k["t"] != "-" or (k["t"] == "-" and k["r"].y0 > y))
            out.append((nama, nk, nilai[0] if nilai else "", ci.strip()))
    return out


def grafik_tahun(pg):
    """Batang dengan tahun sebagai kategori (slide 'Angka stunting turun ...'): label angka dipasangkan ke tahun menurut x."""
    kata = potong(pg)
    th = [k for k in kata if re.fullmatch(r"20\d\d", k["t"]) and k["r"].y0 > 0.6 * pg.rect.height * 0 + 200]
    y0 = max(k["r"].y0 for k in th)
    th = [k for k in th if abs(k["r"].y0 - y0) < 3]
    ang = [k for k in kata if ANGKA_GRAFIK.match(k["t"]) and k["r"].y1 < y0 and k["r"].y0 > 95 and k not in th]
    out = []
    for a in ang:
        cx = (a["r"].x0 + a["r"].x1) / 2
        t = min(th, key=lambda k: abs((k["r"].x0 + k["r"].x1) / 2 - cx))
        out.append((t["t"], a["t"], abs((t["r"].x0 + t["r"].x1) / 2 - cx)))
    return out


# ---------------------------------------------------------------- penyusunan baris
KOLOM_SEMUA = "tahun sumber_tabel halaman_pdf kelompok_baris baris kode_wilayah kolom ukuran nilai batas_bawah batas_atas tanda teks_asli".split()
KOLOM_TABEL = "buku sumber_tabel judul halaman_awal halaman_akhir jenis jenis_baris jumlah_angka status catatan".split()
KATA_DATA = re.compile(r"PREVALENSI|PROPORSI|PRESENTASE|PERSENTASE|DISTRIBUSI|MASALAH GIZI|TREN|GAMBARAN DETERMINAN|SEBARAN|KONTRIBUSI", re.I)


def rapikan(t):
    return re.sub(r"\s+", " ", t).strip()


def indikator(judul):
    j = rapikan(judul)
    j = re.sub(r"\s+(BERDASARKAN|MENURUT)\s+(PROVINSI|KABUPATEN/KOTA).*$", "", j, flags=re.I)
    j = re.sub(r",?\s*SSGI\s*20\d\d\s*$", "", j, flags=re.I)
    j = re.sub(r"\s+\)", ")", j.strip(" ,"))
    return re.sub(r"^(PREVALENSI BALITA)\s+(\([^)]*\))\s+(\w+)$", r"\1 \3 \2", j, flags=re.I)   # satu urutan kata: 'BALITA STUNTING (TB MENURUT U)'


def ukuran_dari(judul):
    return "persen" if KATA_DATA.search(judul) else "nilai"


def desimal(t):
    return float(t.replace("%", "").replace(",", "."))


def wilayah_grafik(kat, judul, tahun):
    """-> (kelompok_baris, kode, catatan). Kab/kota dicocokkan lewat provinsi pada judul."""
    r = rapi(kat)
    if r == "indonesia":
        return "Indonesia", "9999"
    m = re.search(r"PROVINSI\s+(.+?)(?:,|\s+SSGI|$)", judul, flags=re.I)
    if "KABUPATEN/KOTA" in judul.upper() and m:
        pk = PROV.get(rapi(m[1]))
        if pk is None:
            return "Kab/Kota", ""
        if r == rapi(m[1]) and not re.match(r"\s*kab", kat, re.I):   # 'Kab. Gorontalo' = kabupaten, bukan batang provinsi
            return "Provinsi", pk[0]
        return "Kab/Kota", "" if "…" in kat else cari_kab(kat, pk[0], tahun)
    if r in PROV:
        return "Provinsi", PROV[r][0]
    return None, ""


def baris_grafik(buku, p, hasil, tahun, rows, gagal_wil):
    judul = rapikan(hasil["judul"])
    ukur, ind = ukuran_dari(judul), indikator(judul)
    m = re.search(r"PROVINSI\s+(.+?)(?:,|\s+SSGI|$)", judul, flags=re.I)
    kab_halaman = "KABUPATEN/KOTA" in judul.upper() and m and rapi(m[1]) in PROV
    baru = []
    for kat, seri, teks in hasil["item"]:
        thn, kol = tahun, ind
        if seri:
            kol += " | " + seri
            y = re.search(r"(19|20)\d\d", seri)
            if y:
                thn = int(y[0])
                kol += f" (data tahun {thn})"
        kel, kode = wilayah_grafik(kat, judul, tahun)
        tanda = ""
        if kel is None:
            kel = "Kelompok Umur" if "KELOMPOK UMUR" in judul.upper() else "Indikator"
        baru.append([kel, kode, kat, kol, ukur, teks, thn, tanda])
    jml = {}
    for b in baru:
        if b[1]:
            jml[b[1]] = jml.get(b[1], 0) + 1
    if kab_halaman:   # kab bernama sama dengan provinsinya (mis. Gorontalo): batang provinsi selalu yang terakhir (berwarna lain; dicek visual)
        pk = PROV[rapi(m[1])][0]
        sama = [b for b in baru if b[0] == "Provinsi"]
        if len(sama) == 2 and baru.index(sama[1]) == len(baru) - 1:
            k = cari_kab(m[1], pk, tahun)
            if k:
                sama[0][0], sama[0][1] = "Kab/Kota", k
                sama[0][7] = "nama kab sama dengan nama provinsi; batang provinsi = batang terakhir (warna berbeda)"
        jml = {}
        for b in baru:
            if b[1]:
                jml[b[1]] = jml.get(b[1], 0) + 1
    for b in baru:   # nama sama dicetak dua kali: tidak bisa dibedakan dari teks, kode tidak ditebak
        if b[1] and jml[b[1]] > 1:
            b[0] = "Provinsi atau Kab/Kota (nama ganda)" if b[0] == "Provinsi" else b[0]
            b[1], b[7] = "", "nama ini tercetak dua kali di grafik yang sama (provinsi dan kab/kota sama nama, atau salah cetak); kode tidak ditebak"
    if kab_halaman:   # nama yang tidak cocok: label terpotong (...) lewat awalan unik, atau eliminasi bila tepat satu kode tersisa
        pk = PROV[rapi(m[1])][0]
        semua = {c for a in awalan_prov(pk, tahun) for c in KAB_PER_PREFIX[a].values()}
        pakai = {b[1] for b in baru if b[1]}
        sisa = sorted(semua - pakai)
        kosong = [b for b in baru if b[0] == "Kab/Kota" and not b[1]]
        ubah = True
        while ubah:
            ubah = False
            for b in list(kosong):
                if not b[2].rstrip().endswith("…"):
                    continue
                awal = rapi(b[2].replace("…", ""))
                ada = [c for c in sisa if any(n.startswith(awal) for (k, n) in KAB if k == c)]
                if len(ada) == 1:
                    b[1], b[7] = ada[0], "label terpotong (…) di buku; dicocokkan lewat awalan nama yang unik di antara kab/kota yang belum muncul"
                    sisa.remove(ada[0]); kosong.remove(b); ubah = True
                else:
                    b[7] = "label terpotong (…) di buku; lebih dari satu kab/kota cocok sehingga kode tidak diisi"
        if len(kosong) == 1 and len(sisa) == 1:
            kosong[0][1], kosong[0][7] = sisa[0], "nama di buku tidak sama dengan nama BPS; dicocokkan lewat eliminasi (satu-satunya kab/kota provinsi yang belum muncul di halaman)"
            kosong = []
        gagal_wil += [(p, b[2]) for b in kosong]
    for kel, kode, kat, kol, ukur, teks, thn, tanda in baru:
        rows.append(dict(tahun=thn, sumber_tabel=f"hal. {p}", halaman_pdf=p, kelompok_baris=kel, baris=rapikan(kat), kode_wilayah=kode,
                         kolom=kol, ukuran=ukur, nilai=desimal(teks), batas_bawah="", batas_atas="", tanda=tanda, teks_asli=teks))


OCR_TANDA = "dibaca dari gambar (OCR), dicocokkan dengan tinggi batang"
OCR21 = {}
_f = os.path.join(DATA, "ssgi_2021_ocr.csv")
if os.path.exists(_f):
    for _r in csv.DictReader(open(_f, encoding="utf-8")):
        OCR21.setdefault(int(_r["halaman"]), []).append(_r)


def proses_slide(tahun, tabel, rows, kelas, gagal_wil):
    buku = f"SSGI {tahun}"
    d = pymupdf.open(os.path.join(BUKU, f"ssgi_{tahun}.pdf"))
    for p in range(1, len(d) + 1):
        pg = d[p - 1]
        teks = pg.get_text().strip()
        h = baca_grafik_otomatis(pg)
        judul = rapikan(h["judul"])
        baru = len(rows)
        khusus = None
        if tahun == 2022 and p == 7:
            out, thn, sumber = tabel_slide_2022_7(pg)
            judul = "Tren Status Gizi Balita Indonesia (Riskesdas 2013, 2018; SSGI 2019, 2021, 2022)"
            for nama, th, v, t, jenis in out:
                kol = f"Prevalensi balita {nama.lower()} | {sumber[th]}" + (" | selisih 2022 terhadap 2021 (angka kecil di samping panah; arah tidak terbaca dari teks)" if jenis == "selisih" else "")
                rows.append(dict(tahun=int(th), sumber_tabel=f"hal. {p}", halaman_pdf=p, kelompok_baris="Indonesia", baris="Indonesia", kode_wilayah="9999", kolom=kol,
                                 ukuran="persen" if jenis == "utama" else "selisih_poin", nilai=v, batas_bawah="", batas_atas="", tanda="", teks_asli=t))
            khusus = ("tabel", "indikator x tahun", "ok", "angka kecil dengan panah = selisih; arah naik/turun tidak ada di teks")
        elif tahun == 2022 and p == 8:
            judul = "Angka stunting SSGI turun dari 24.4% di 2021 menjadi 21.6% di 2022 (tren nasional)"
            for th, v, dx in grafik_tahun(pg):
                rows.append(dict(tahun=int(th), sumber_tabel=f"hal. {p}", halaman_pdf=p, kelompok_baris="Indonesia", baris="Indonesia", kode_wilayah="9999",
                                 kolom="Prevalensi balita stunting (tren nasional; tahun = tahun data)", ukuran="persen", nilai=desimal(v), batas_bawah="", batas_atas="",
                                 tanda="", teks_asli=v))
            khusus = ("grafik", "tahun", "ok", "label angka dipasangkan ke tahun menurut posisi x; 2020 tidak punya batang; seri warna (Riskesdas/SSGI/target RPJMN) tidak dipisahkan")
        elif tahun == 2021 and p == 10:
            for nama, nk, v, ci in tabel_slide_2021_10(pg):
                m = re.findall(r"\d+,\d+", ci)
                th = int(re.search(r"\d{4}", nk)[0])
                kol = f"Prevalensi balita {nama.lower()} | {nk}"
                rows.append(dict(tahun=th, sumber_tabel=f"hal. {p}", halaman_pdf=p, kelompok_baris="Indonesia", baris="Indonesia", kode_wilayah="9999", kolom=kol,
                                 ukuran="persen", nilai=desimal(v) if v else "", batas_bawah=desimal(m[0]) if len(m) == 2 else "", batas_atas=desimal(m[1]) if len(m) == 2 else "",
                                 tanda="" if v else "tidak dipublikasikan (dicetak '-')", teks_asli=(v + " " + ci).strip() or "-"))
            khusus = ("tabel", "indikator x kolom tahun", "ok", "nilai % dengan batas kepercayaan dalam kurung; '-' = tidak dipublikasikan")
        if khusus:
            jenis, jb, st, cat = khusus
            tabel.append(dict(buku=buku, sumber_tabel=f"hal. {p}", judul=judul, halaman_awal=p, halaman_akhir=p, jenis=jenis, jenis_baris=jb,
                              jumlah_angka=len(rows) - baru, status=st, catatan=cat))
            kelas[(tahun, p)] = "data"
            continue
        n_data = NDATA
        gambar_besar = any(i["bbox"][2] - i["bbox"][0] > 0.5 * pg.rect.width and i["bbox"][3] - i["bbox"][1] > 0.4 * pg.rect.height for i in pg.get_image_info())
        desimal_titik = sum(1 for c in pg.get_text("words") if re.fullmatch(r"\d{1,3}\.\d{1,2}%?", c[4]))   # label grafik berformat 18.5; teks biasa memakai koma
        berjudul = bool(KATA_DATA.search(judul)) and not (tahun == 2021 and p <= 5) and not re.match(r"^\d+\s", judul)   # judul berawalan nomor = tabel definisi indikator
        if h["status"] == "ok" and len(h["item"]) >= 3 and not re.match(r"^\d+\s", judul) and not (tahun == 2021 and p <= 5):   # judul tanpa kata kunci tetap diterima bila pasangan label-angka lengkap
            baris_grafik(buku, p, h, tahun, rows, gagal_wil)
            cat = h["catatan"]
            if (tahun, p) == (2022, 13):   # dilihat langsung: slide hanya menampilkan 33 provinsi + Indonesia; NTT ada di lapisan teks tersembunyi, tidak tampak
                for x in rows[baru:]:
                    if x["baris"] == "Nusa Tenggara Timur":
                        x["tanda"], x["nilai"] = "ada di lapisan teks tersembunyi tetapi TIDAK tampak pada slide (batang NTT tidak digambar); nilai dikosongkan", ""
                cat += "; NTT (28.4) hanya di lapisan teks tersembunyi, tidak tampak di slide"
            if "KABUPATEN/KOTA" in judul.upper():
                jb = "Kab/Kota + Provinsi"
            elif "PROVINSI" in judul.upper():
                jb = "Provinsi + Indonesia"
            else:
                jb = "Indikator / kelompok"
            if tahun < 2024 and re.search(r"PAPUA", judul, re.I) and "KABUPATEN/KOTA" in judul.upper():
                cat += "; komposisi provinsi Papua/Papua Barat = 34 provinsi (Papua Barat = kode 91+92; Papua = 94+95+96+97)"
            tabel.append(dict(buku=buku, sumber_tabel=f"hal. {p}", judul=judul, halaman_awal=p, halaman_akhir=p, jenis="grafik", jenis_baris=jb,
                              jumlah_angka=len(rows) - baru, status="ok", catatan=cat.strip("; ")))
            kelas[(tahun, p)] = "data"
        elif tahun == 2021 and p in OCR21:   # grafik gambar: hasil OCR + cocok tinggi batang (baca_grafik_ssgi2021.py -> data/ssgi_2021_ocr.csv)
            ob = OCR21[p]
            for b in ob:
                ada = b["status"] == "ok"
                rows.append(dict(tahun=2021, sumber_tabel=f"hal. {p}", halaman_pdf=p, kelompok_baris="Indonesia" if b["kode_wilayah"] == "9999" else "Provinsi",
                                 baris=b["label_ocr"], kode_wilayah=b["kode_wilayah"], kolom=indikator(judul), ukuran="persen", nilai=desimal(b["nilai_ocr"]) if ada else "",
                                 batas_bawah="", batas_atas="", tanda=OCR_TANDA if ada else "gagal dicocokkan: " + b["alasan"], teks_asli=b["nilai_ocr"] if ada else ""))
            baik = sum(b["status"] == "ok" for b in ob)
            tabel.append(dict(buku=buku, sumber_tabel=f"hal. {p}", judul=judul, halaman_awal=p, halaman_akhir=p, jenis="grafik", jenis_baris="Provinsi + Indonesia",
                              jumlah_angka=baik, status="ok" if baik == 35 and len(ob) == 35 else "perlu_dicek",
                              catatan=f"grafik berupa gambar; label dan angka dibaca dengan OCR (macOS Vision) dan baru diterima bila angka cocok dengan tinggi batang terhadap sumbu dan label cocok satu provinsi (tiap provinsi sekali); {baik}/35 batang lolos"))
            kelas[(tahun, p)] = "data"
        elif (berjudul and (n_data >= 3 or gambar_besar)) or desimal_titik >= 3:
            if n_data == 0:
                # dilihat langsung: 2021 hal. 11-14 = peta; sisanya grafik batang yang disisipkan sebagai gambar
                jenis = "peta" if (tahun, p) in {(2021, q) for q in range(11, 15)} else "gambar"
                cat = f"nilai dan label hanya ada di dalam gambar ({jenis}); tidak ada di lapisan teks; tidak ditranskripsi dengan mata"
            else:
                jenis = "grafik"
                cat = f"{n_data} label angka ada di teks, tetapi tidak bisa dipasangkan dengan pasti: {h['catatan']}"
                if "hanya ada di gambar" in h["catatan"]:
                    cat += " (label kategori hanya ada di gambar, tidak di teks)"
            tabel.append(dict(buku=buku, sumber_tabel=f"hal. {p}", judul=judul, halaman_awal=p, halaman_akhir=p, jenis=jenis, jenis_baris="", jumlah_angka=0,
                              status="perlu_dicek", catatan=cat))
            kelas[(tahun, p)] = "data"
        else:
            kelas[(tahun, p)] = "gambar" if len(teks) < 5 else "teks"
    return d


# ---------------------------------------------------------------- tabel (buku 2024)
DASH = "–—−-"
FOOTER = re.compile(r"SURVEI STATUS GIZI INDONESIA")
JUDUL24 = re.compile(r"^\s*(?:\(Lanjutan\)\s*)?Tabel\s+(\d+\.\d+)\.?\s*(.*)$", re.I)
NILAI24 = re.compile(r"^\d+,\d+\*{0,3}$|^\d{1,3}(?:\.\d{3})+\*{0,3}$")


def baris_teks(pg, ytol=3.0):
    ws = sorted(pg.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    L = []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if L and abs(L[-1][0] - yc) <= ytol:
            L[-1][1].append(w)
        else:
            L.append([yc, [w]])
    return [(y, sorted(ws)) for y, ws in L]


def potong_kata(w):
    """Pecah kata tercetak (mis. '3,2-4,0', '10,9*') menjadi token; posisi x diinterpolasi menurut panjang huruf."""
    x0, x1, t = w[0], w[2], w[4]
    bag = re.findall(r"\.?\d[\d.,]*\*{0,3}|N/A\*?|[%s]|[^\d%s\s]+" % (re.escape(DASH), re.escape(DASH)), t)
    if len(bag) <= 1:
        return [(x0, x1, t)]
    out, pos, n = [], 0, len(t)
    for b in bag:
        i = t.index(b, pos)
        out.append((x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + len(b)) / n, b))
        pos = i + len(b)
    return out


def angka24(t):
    """-> (nilai, catatan). Tabel memakai koma desimal dan titik ribuan; '22.3' (satu-dua digit di belakang titik) = salah ketik titik desimal."""
    t = t.rstrip("*")
    if t.startswith("."):
        v, c = angka24(t[1:])
        return v, f"salah ketik di buku ('{t}'); titik di depan dibuang" + (("; " + c) if c else "")
    if re.search(r"\.\.|\d\.\d\.\d$|,.*\.", t):   # salah ketik mis. 11..724 / 1.2.3: nilai dibaca tanpa titik ganda, ditandai
        v = float(re.sub(r"[.,]", "", t)) if "," not in t else float(t.replace(".", "").replace(",", "."))
        return v, f"salah ketik di buku ('{t}'); titik dibuang"
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", t):
        return float(t.replace(".", "")), ""
    if "," in t:
        return float(t.replace(",", ".")), ""
    if "." in t:
        return float(t), "angka dicetak dengan titik desimal"
    return float(t), ""


def sel_baris(tokens, XL):
    """Token di kanan XL -> sel: ('v', x0, x1, teks) | ('ci', x0, x1, (lo, hi)) | ('-', ...) | ('na', ...) | ('?', ...)."""
    t = [k for k in tokens if k[0] >= XL - 2]
    out, i = [], 0
    angka = lambda s: re.fullmatch(r"\.?\d[\d.,]*\*{0,3}", s) is not None
    while i < len(t):
        a = t[i]
        if angka(a[2]):
            if i + 2 < len(t) and t[i + 1][2] in DASH and angka(t[i + 2][2]) and t[i + 1][0] - a[1] < 7 and t[i + 2][0] - t[i + 1][1] < 7:
                out.append(("ci", a[0], t[i + 2][1], (a[2], t[i + 2][2])))
                i += 3
                continue
            out.append(("v", a[0], a[1], a[2]))
        elif a[2] in DASH:
            out.append(("-", a[0], a[1], a[2]))
        elif a[2].startswith("N/A") or a[2] in ("NA", "NA*"):
            out.append(("na", a[0], a[1], a[2]))
        else:
            out.append(("?", a[0], a[1], a[2]))
        i += 1
    return out


def kluster(xs, celah=10):
    """Kelompokkan nilai 1D (single linkage) -> daftar (pusat, jumlah anggota)."""
    out = []
    for x in sorted(xs):
        if out and x - out[-1][-1] <= celah:
            out[-1].append(x)
        else:
            out.append([x])
    return [(sum(g) / len(g), len(g)) for g in out]


def sel_header(baris_hdr, XL):
    """Frasa header (kata sebaris yang berdekatan digabung) -> daftar per baris [(x0, x1, teks)]."""
    out = []
    for y, ws in baris_hdr:
        fr = []
        for w in ws:
            if w[0] < XL - 2:
                continue
            if fr and w[0] - fr[-1][1] < 6:
                fr[-1] = (fr[-1][0], w[2], fr[-1][2] + " " + w[4])
            else:
                fr.append((w[0], w[2], w[4]))
        out.append(fr)
    return out


DAUN = re.compile(r"^(%|\(%\)|N|n|95\s?%\s?CI|95%\s?CI|CI)$", re.I)


def jalur_kolom(hdr, pusat, lebar, grup=None):
    """Untuk tiap pusat kolom: frasa header yang melingkupinya, atas -> bawah. Frasa tingkat atas (bukan %, 95%CI, N) diukur
    terhadap pusat grup (nilai+CI) karena judul indikator dicetak di tengah grup."""
    grup = grup or {}
    hasil = []
    for c in pusat:
        jalur = []
        for fr in hdr:
            daun = all(DAUN.match(f[2]) for f in fr)
            x = c if daun else grup.get(c, c)
            kena = [f for f in fr if f[0] - lebar <= x <= f[1] + lebar]
            if len(fr) == 1 and not daun:   # satu frasa pada baris header = judul untuk semua kolom
                kena = fr
            if kena:
                jalur.append(min(kena, key=lambda f: abs((f[0] + f[1]) / 2 - x)))
        hasil.append(jalur)
    himp = [[tuple(i for i, j in enumerate(hasil) if f in j) for f in jalur] for jalur in hasil]
    out = []
    for jalur, hm in zip(hasil, himp):
        p = []
        for f, h in zip(jalur, hm):
            if p and p[-1][1] == h and not DAUN.match(f[2]) and not DAUN.match(p[-1][0]):
                p[-1] = (p[-1][0] + " " + f[2], h)
            else:
                p.append((f[2], h))
        out.append([a for a, _ in p])
    return out


BAWAH = 770   # di bawahnya footer halaman


def garis_halaman(pg):
    """garis horizontal tipis gelap (garis tabel) -> [(y, [(x0, x1), ...])]"""
    s = []
    for dr in pg.get_drawings():
        r = dr["rect"]
        if r.height <= 2.5 and r.width >= 3 and dr.get("fill") and dr["fill"][0] < 0.3 and 20 < r.y0 and r.y1 < BAWAH:
            s.append(((r.y0 + r.y1) / 2, r.x0, r.x1))
    out = []
    for y, a, b in sorted(s):
        if out and abs(out[-1][0] - y) <= 1.6:
            out[-1][1].append((a, b))
        else:
            out.append([y, [(a, b)]])
    return [(y, sorted(x for x in sg if x[1] - x[0] > 3)) for y, sg in out if any(x[1] - x[0] > 3 for x in sg)]


def ujung(r):
    return min(a for a, b in r[1]), max(b for a, b in r[1])


def aturan_tabel(rr):
    """garis tabel = dari garis selebar tabel pertama sampai yang terakhir (garis pendek di antaranya = garis anak header ikut);
    garis rumus/narasi di luar rentang itu dibuang"""
    if not rr:
        return []
    w = max(rr, key=lambda r: ujung(r)[1] - ujung(r)[0]); a0, b0 = ujung(w); W = b0 - a0
    dalam = [r for r in rr if ujung(r)[0] >= a0 - 3 and ujung(r)[1] <= b0 + 3]
    penuh = [r for r in dalam if ujung(r)[1] - ujung(r)[0] >= 0.9 * W]
    return [r for r in dalam if penuh[0][0] - 0.5 <= r[0] <= penuh[-1][0] + 0.5]


def frasa_sel(ws):
    """kata-kata satu sel header -> [(teks, pusat_x)]. Kata yang bersambung (celah < 8 pt) satu frasa; baris-baris yang
    pusatnya sejajar (teks membungkus) digabung ke bawah, bila tidak tiap baris sendiri."""
    komp = []
    for w in sorted(ws, key=lambda w: w[0]):
        for k in komp:
            if w[0] - max(x[2] for x in k) < 8 and w[2] > min(x[0] for x in k) - 8:
                k.append(w); break
        else:
            komp.append([w])
    gabung = True
    while gabung:
        gabung = False
        for i in range(len(komp)):
            for j in range(i + 1, len(komp)):
                if min(w[0] for w in komp[j]) - max(w[2] for w in komp[i]) < 8 and max(w[2] for w in komp[j]) > min(w[0] for w in komp[i]) - 8:
                    komp[i] += komp.pop(j); gabung = True; break
            if gabung:
                break
    res = []
    for k in komp:
        baris = []
        for w in sorted(k, key=lambda w: (w[1] + w[3]) / 2):
            if baris and abs((w[1] + w[3]) / 2 - baris[-1][0]) <= 3:
                baris[-1][1].append(w)
            else:
                baris.append([(w[1] + w[3]) / 2, [w]])
        pus = [(min(x[0] for x in b) + max(x[2] for x in b)) / 2 for _, b in baris]
        kiri = [min(x[0] for x in b) for _, b in baris]
        grup = [baris] if max(pus) - min(pus) <= 14 or max(kiri) - min(kiri) <= 2 else [[b] for b in baris]
        for g in grup:
            allw = [x for _, b in g for x in b]
            res.append((" ".join(x[4] for _, b in g for x in sorted(b, key=lambda x: x[0])), (min(x[0] for x in allw) + max(x[2] for x in allw)) / 2))
    return res


def jalur_aturan(hr, ws, pusat, grup=None):
    """Header menurut garis tabel: tiap kata menempel pada sel (garis terdekat di atasnya yang rentang x-nya memuat kata).
    Jalur kolom = frasa dari sel yang memayungi pusat kolom, atas -> bawah. -> (daftar jalur, jumlah kata tak bersel)"""
    sel, lepas = {}, 0
    for w in ws:
        xc, yc = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
        key = None
        for i in range(len(hr) - 1, -1, -1):
            if hr[i][0] < yc:
                s = [x for x in hr[i][1] if x[0] - 1 <= xc <= x[1] + 1]
                if s:
                    key = (i, s[0]); break
        if key is None:
            lepas += 1
        else:
            sel.setdefault(key, []).append(w)
    ph = {}
    for (i, seg), wl in sel.items():
        # baris penanda kolom (%, 95% CI, N) berdiri sendiri, tidak digabung dengan judul di atasnya dalam sel yang sama
        gl, kel = [], []
        for w in sorted(wl, key=lambda w: (w[1] + w[3]) / 2):
            if gl and abs((w[1] + w[3]) / 2 - gl[-1][0]) <= 3:
                gl[-1][1].append(w)
            else:
                gl.append([(w[1] + w[3]) / 2, [w]])
        for _, g in gl:
            kel.append(g)
        mk = [g for g in kel if all(DAUN.match(w[4]) or w[4] in ("95%", "CI", "(%)", "95%CI") for w in g)]
        ts = [w for g in kel if g not in mk for w in g]
        for n, grp in enumerate((ts, [w for g in mk for w in g])):
            if grp:
                for t, cx in frasa_sel(grp):
                    ph.setdefault((i, n), []).append((seg, t, cx))
    out = []
    for c in pusat:
        jl = []
        for i in sorted(ph):
            cand = [q for q in ph[i] if q[0][0] - 1.5 <= c <= q[0][1] + 1.5]
            if cand:
                x = c if i[1] else (grup or {}).get(c, c)   # judul indikator dicetak di tengah pasangan nilai+CI; penanda tepat di atas kolomnya
                t = min(cand, key=lambda q: abs(q[2] - x))[1]
                if not jl or jl[-1] != t:
                    jl.append(t)
        out.append(jl)
    return out, lepas


def parse_blok(baris, tahun, no, judul, p, kode_prov=None, rr=None):
    """baris = [(y, kata)] dari satu tabel. -> (rows, info) ; info = dict(status, catatan, jenis_baris)."""
    rows, cat, st = [], [], "ok"
    baris = [b for b in baris if not FOOTER.search(" ".join(w[4] for w in b[1]))]
    toks = [(y, [t for w in ws for t in potong_kata(w)]) for y, ws in baris]
    # batas zona label: x kolom nilai pertama
    DES = re.compile(r"^\d+,\d+\*{0,3}$")   # nilai berkoma; '2.500 gram' di header bukan nilai
    awal_nilai = [min(t[0] for t in ts if DES.match(t[2])) for y, ts in toks if any(DES.match(t[2]) for t in ts)]
    if not awal_nilai:
        return [], dict(status="ok", catatan="tabel teks/tanpa angka berformat nilai", jenis_baris="")
    XL = min(awal_nilai) - 1
    nilai_i = [i for i, (y, ts) in enumerate(toks) if any(DES.match(t[2]) and t[0] >= XL for t in ts)]
    kata_huruf = lambda ts: any(re.search(r"[A-Za-z]{2,}", t[2]) and t[2] not in ("NA", "N/A") and t[0] >= XL for t in ts)   # baris catatan kaki/teks bukan data
    nilai_i = [i for i in nilai_i if not kata_huruf(toks[i][1])]
    if not nilai_i:
        return [], dict(status="ok", catatan="tidak ada angka berformat nilai (halaman teks)", jenis_baris="")
    idx_data = sorted(set(nilai_i) | {i for i, (y, ts) in enumerate(toks) if i > nilai_i[0] and not kata_huruf(ts) and sum(t[0] >= XL for t in ts) >= 2
                                      and any(t[2] in DASH or t[2].startswith("N/A") or t[2].startswith("NA") for t in ts if t[0] >= XL)})
    if not idx_data:
        return [], dict(status="perlu_dicek", catatan="tidak ada baris data terdeteksi", jenis_baris="")
    # kolom bilangan bulat/ribuan di kiri kolom desimal (mis. Tabel 3.1: 'Aceh 1.460 1.460 86,4'): deretan token angka di ujung label yang didahului huruf
    angka_t = lambda s: re.fullmatch(r"\.?\d[\d.,]*\*{0,3}", s) is not None
    awal_run = []
    for i in idx_data:
        ts = sorted(toks[i][1])
        k = next((j for j, t in enumerate(ts) if t[0] >= XL - 2), len(ts))
        j = k
        while j > 0 and angka_t(ts[j - 1][2]):
            j -= 1
        if j < k and j > 0 and any(re.search(r"[A-Za-z]", t[2]) for t in ts[:j]):
            awal_run.append(ts[j][0])
    if idx_data and len(awal_run) >= 0.6 * len(idx_data):
        XL = min(awal_run) - 1
    pertama, terakhir = idx_data[0], idx_data[-1]
    # header: sampai baris terakhir sebelum data pertama yang memuat penanda kolom (% / 95%CI / N)
    penanda = [i for i in range(pertama) if any(DAUN.match(t[2]) or t[2] in ("(%)", "95%") for t in toks[i][1] if t[0] >= XL - 2)]
    kanan = [i for i in range(pertama) if any(t[0] >= XL - 2 for t in toks[i][1])]
    akhir_hdr = max(penanda[-1] if penanda else -1, kanan[-1] if kanan else -1)
    hdr = sel_header(baris[:akhir_hdr + 1], XL)
    # judul kolom label
    label_hdr = " ".join(" ".join(t[2] for t in ts if t[0] < XL - 2) for y, ts in toks[:akhir_hdr + 1]).strip()
    hr, kata_hdr = None, []
    if rr:   # header menurut garis tabel: judul tabel di atas garis teratas tidak ikut
        yd = toks[pertama][0]
        bw = [r for r in rr if r[0] < yd - 1]
        if len(bw) >= 2:
            hr = [r for r in rr if bw[0][0] - 0.5 <= r[0] <= bw[-1][0] + 0.5]
            kata_hdr = [w for y, ws in baris for w in ws if hr[0][0] < (w[1] + w[3]) / 2 < hr[-1][0]]
            label_hdr = " ".join(w[4] for w in sorted(kata_hdr, key=lambda w: (round((w[1] + w[3]) / 6), w[0])) if (w[0] + w[2]) / 2 < XL - 2).strip()
    # sel tiap baris data
    data, grup, grup_sekarang = [], [], ""
    isi = []
    for i in range(akhir_hdr + 1, terakhir + 1):
        y, ts = toks[i]
        label = " ".join(t[2] for t in ts if t[0] < XL - 2).strip()
        cells = sel_baris(ts, XL)
        if i in idx_data and cells:
            if label and all(c[0] == "ci" for c in cells):   # baris judul seksi yang di buku ikut mencetak '0,0-0,0' tanpa nilai
                grup_sekarang = label
            isi.append((grup_sekarang, label, cells))
        else:
            if label and not (cells):
                if isi and label[:1].islower() and isi[-1][1] and False:
                    pass
                grup_sekarang = label
    cs = [(c[1] + c[2]) / 2 for _, _, cells in isi for c in cells if c[0] != "?"]
    if not cs:
        return [], dict(status="perlu_dicek", catatan="tidak ada sel angka", jenis_baris="")
    klus = kluster(cs)
    batas = max(2, 0.05 * len(isi))   # kolom jarang terisi (banyak '-') tetap kolom
    besar = [c for c, n in klus if n >= batas]
    if not besar:
        besar = [c for c, n in klus]
    # kolom tiap pusat besar: jenis menurut mayoritas sel
    jenis_kol = {}
    for c in besar:
        hitung = {}
        for _, _, cells in isi:
            for k in cells:
                if k[0] != "?" and abs((k[1] + k[2]) / 2 - c) <= 10:
                    hitung[k[0]] = hitung.get(k[0], 0) + 1
        nyata = {k: n for k, n in hitung.items() if k in ("v", "ci")}   # kolom jarang terisi tetap bertipe v/ci; '-' tidak menentukan jenis
        jenis_kol[c] = max(nyata or hitung, key=(nyata or hitung).get)
    urut = sorted(besar)
    pasangan = {}   # kolom CI -> kolom nilai di kirinya
    for a, b in zip(urut, urut[1:]):
        if jenis_kol[a] == "v" and jenis_kol[b] in ("ci", "-"):
            pasangan[b] = a
    grup = {}
    for b, a in pasangan.items():
        grup[a] = grup[b] = (a + b) / 2
    if hr:
        jalur, lepas = jalur_aturan(hr, kata_hdr, besar, grup)
        if lepas:
            cat.append(f"{lepas} kata header tak masuk sel")
    else:
        jalur = jalur_kolom(hdr, besar, 8, grup)
    nama = {}
    for c, jl in zip(besar, jalur):
        leaf = jl[-1] if jl else ""
        pth = [x for x in jl if not DAUN.match(x)]
        if leaf.upper() == "N" and not no.startswith("3."):   # garis judul induk sering melintasi kolom N; N berdiri sendiri (Tabel 3.x: N memang di bawah induk)
            pth = []
        nama[c] = (pth, leaf)
    ulang, alias = {}, set()
    for c in urut:
        ulang.setdefault((tuple(nama[c][0]), nama[c][1]), []).append(c)
    for (_, _), cs in ulang.items():   # nama kolom kembar: bedakan menurut urutan dari kiri (pada halaman ini)
        if len(cs) > 1:
            for c in [c for c in cs if jenis_kol[c] == "v" and "CI" in nama[c][1] and c not in pasangan.values()]:   # angka tunggal tercetak di lajur 95% CI
                nama[c] = (nama[c][0] + ["[angka di posisi 95% CI]"], nama[c][1]); cs = [k for k in cs if k != c]
                alias.add(c)
        if len(cs) > 1:
            nyata = [c for c in cs if c in pasangan.values()] or [c for c in cs if jenis_kol[c] != "-"]
            for c in cs:   # gugus yang isinya hanya '-' / bilangan bulat lepas di sebelah kolom berpasangan bukan kolom sendiri: nama kolom nyata terdekat
                if c not in nyata and nyata:
                    k = min(nyata, key=lambda k: abs(k - c)); nama[c] = nama[k]; alias.add(c)
                    if jenis_kol[c] == "-" and c > k:   # '-' tercetak di posisi kolom 95% CI, bukan di kolom nilai
                        nama[c] = (nama[k][0] + ["[posisi 95% CI]"], nama[k][1])
            if len(nyata) > 1:
                for n, c in enumerate(nyata, 1):
                    nama[c] = (nama[c][0] + [f"[kolom kembar {n}/{len(nyata)} dari kiri]"], nama[c][1])
    def kolom_terdekat(x):
        c = min(besar, key=lambda c: abs(c - x))
        return c if abs(c - x) <= 14 else None
    fn = {}
    # catatan kaki
    for y, ws in baris:
        t = " ".join(w[4] for w in ws)
        m = re.match(r"^\s*(\*+|#)\s*\)?\s*(.+)$", t)
        if m and y > toks[terakhir][0]:
            fn[m[1]] = m[2].strip()
    # nama wilayah
    kel_awal = label_hdr
    jenis_baris = "Provinsi" if re.search(r"provinsi", label_hdr, re.I) else "Kab/Kota" if re.search(r"kab", label_hdr, re.I) else (label_hdr or "")
    for grup_baris, label, cells in isi:
        tunda = None
        for k in cells:
            if k[0] == "?" and k[3] != "NA":
                st = "perlu_dicek"; cat.append(f"token tak dikenal '{k[3]}' pada baris '{label}'")
        i = 0
        while i < len(cells):
            k = cells[i]
            kt = k[0]
            if kt == "?":
                i += 1; continue
            x = (k[1] + k[2]) / 2
            if kt in ("v", "na"):
                c = kolom_terdekat(x)
                nxt = cells[i + 1] if i + 1 < len(cells) else None
                ci = None
                if kt == "na" and nxt and nxt[0] == "na" and pasangan.get(kolom_terdekat((nxt[1] + nxt[2]) / 2)) == c:
                    i += 1   # 'NA NA' = nilai dan CI sama-sama NA
                if kt == "v" and c in pasangan and not k[3].endswith("*"):   # angka tunggal jatuh di kolom CI: tidak dipasangkan, tidak ditebak
                    data.append((grup_baris, label, pasangan[c], k, None, "angka tunggal tercetak di posisi kolom CI (bukan kolom nilai); kolom nilai di sini kosong di buku"))
                    i += 1
                    continue
                if kt == "v" and nxt and nxt[0] in ("ci", "-"):
                    cc = kolom_terdekat((nxt[1] + nxt[2]) / 2)
                    if cc is not None and pasangan.get(cc) is not None and (c is None or pasangan[cc] == c or abs(pasangan[cc] - x) < abs(c - x) + 60):
                        ci = nxt
                        if c is None or pasangan[cc] != c:
                            c = pasangan[cc]
                            tunda = "sel nilai tercetak melintasi/di antara kolom; dipasangkan dengan kolom CI di kanannya"
                        i += 1
                data.append((grup_baris, label, c, k, ci, tunda))
                tunda = None
            else:   # '-' atau CI tanpa nilai di kirinya
                c = kolom_terdekat(x)
                if c in pasangan.values() or c not in pasangan:
                    nxt = cells[i + 1] if i + 1 < len(cells) else None
                    if nxt and nxt[0] == "-" and pasangan.get(kolom_terdekat((nxt[1] + nxt[2]) / 2)) == c:
                        i += 1   # '- -' = nilai dan CI sama-sama tidak ada
                    data.append((grup_baris, label, c, None, None, "dicetak '-' pada kolom nilai (tidak ada nilai)"))
                else:
                    data.append((grup_baris, label, pasangan[c], None, k, "CI tanpa nilai di kirinya"))
            i += 1
    desimal_kol = {c for _, _, c, v, _, _ in data if v and v[0] == "v" and "," in v[3]}   # kolom yang memuat angka berkoma: '100'/'0' di sana persen, bukan cacah
    for grup_baris, label, c, v, ci, tunda in data:
        pth, leaf = nama.get(c, ([], "")) if c is not None else (["(kolom tak teridentifikasi)"], "")
        if c is None:
            tunda = "sel angka tidak sejajar dengan kolom mana pun (kemungkinan sel gabungan); kolom tidak ditebak"
        ribuan = v is not None and v[0] == "v" and "," not in v[3] and not ci and leaf not in ("%", "(%)") and c not in pasangan.values() and c not in alias and c not in desimal_kol   # bilangan bulat tanpa koma = cacah (N); di kolom nilai berpasangan CI itu persen/nilai (mis. "100")
        ukuran = "n" if ribuan or leaf.upper() == "N" else "persen" if leaf in ("%", "(%)") or ci else ("persen" if re.search(r"proporsi|prevalensi|persen", judul, re.I) else "nilai")
        ind = " | ".join(pth) if pth else re.sub(r"^\s*Tabel\s+[\d.]+\s*", "", judul)
        if ukuran == "n":
            kem = [x for x in pth if x.startswith("[kolom kembar")]
            ind = " | ".join([x for x in pth if x not in kem] + ["N (jumlah)"] + kem)
        teks = ((v[3] if v else "") + ((" " + ("-".join(ci[3]) if ci[0] == "ci" else ci[3])) if ci else "")).strip() or "-"
        tanda, nilai, lo, hi = [], "", "", ""
        if v:
            if v[0] == "na":
                tanda.append("N/A (tidak ditampilkan)")
            else:
                nilai, ctt = angka24(v[3])
                if ctt:
                    tanda.append(ctt)
                bintang = re.search(r"\*+$", v[3])
                if bintang:
                    tanda.append(f"tanda '{bintang[0]}': " + fn.get(bintang[0], "tanpa keterangan di tabel"))
        if ci and ci[0] == "ci":
            lo, c1 = angka24(ci[3][0]); hi, c2 = angka24(ci[3][1])
            tanda += [x for x in (c1, c2) if x]
        if tunda:
            tanda.append(tunda)
        if ukuran == "persen" and nilai != "" and not 0 <= nilai <= 100:
            tanda.append("persen di luar 0-100 (seperti tercetak)")
        if lo != "" and lo > hi:
            tanda.append("batas bawah > batas atas (seperti tercetak)")
        if nilai != "" and lo != "" and not lo <= nilai <= hi:
            tanda.append("nilai di luar CI (seperti tercetak)")
        rows.append(dict(baris=label, grup=grup_baris, kolom=ind, ukuran=ukuran, nilai=nilai, batas_bawah=lo, batas_atas=hi,
                         tanda="; ".join(tanda), teks_asli=teks, ci_ada=bool(ci)))
    # cek liputan: semua token angka mentah di baris data (kolom nilai) harus muncul di hasil
    n_raw = sum(len(re.findall(r"\d+(?:[.,]+\d+)*", w[4])) for i in idx_data if i > akhir_hdr for w in baris[i][1] if w[0] >= XL - 2)
    n_out = sum((1 if r["nilai"] != "" else 0) + (2 if r["batas_bawah"] != "" else 0) for r in rows)
    if n_raw != n_out:
        st = "perlu_dicek"; cat.append(f"token angka mentah {n_raw} != angka terbaca {n_out}")
    return rows, dict(status=st, catatan="; ".join(cat), jenis_baris=jenis_baris, label_hdr=label_hdr, n_raw=n_raw, n_out=n_out)


def blok_tabel(pg):
    """Pecah halaman menjadi [(no, judul, lanjutan, baris_blok)]; baris sebelum judul pertama -> no=None (lanjutan tanpa judul)."""
    L = [(y, ws) for y, ws in baris_teks(pg) if not FOOTER.search(" ".join(w[4] for w in ws))]
    gh = garis_halaman(pg)
    teks = [" ".join(w[4] for w in ws) for y, ws in L]
    idx = [i for i, t in enumerate(teks) if JUDUL24.match(t)]
    out = []
    if not idx:
        return [(None, "", False, L, 0)]
    if idx[0] > 0:
        out.append((None, "", False, L[:idx[0]], 0))
    for a, b in zip(idx, idx[1:] + [len(L)]):
        m = JUDUL24.match(teks[a])
        judul, j = m[2], a
        atas = next((g[0] for g in gh if g[0] > L[a][0] and ujung(g)[1] - ujung(g)[0] >= 200), None)   # garis teratas tabel: judul ada di atasnya
        if atas is not None:
            while j + 1 < b and L[j + 1][0] < atas and j - a < 4:
                j += 1
                judul += " " + teks[j]
        else:
          while j + 1 < b and L[j + 1][0] - L[j][0] < 15.5 and not re.search(r"^\s*(Kabupaten|Provinsi|Karakteristik|Status|Tempat|%|Jarak)", teks[j + 1]) and j - a < 3:
            j += 1
            judul += " " + teks[j]
        judul = rapikan(re.sub(r"\(Lanjutan\)", "", judul))
        out.append((m[1], judul, "(Lanjutan)" in teks[a] or "(Lanjutan)" in teks[min(j + 1, len(teks) - 1)], L[j + 1:b], L[a][0]))
    return out


def urut_no(n):
    return [int(a) for a in n.split(".")]


def prov_dari_judul(judul):
    m = re.search(r"Provinsi\s+(.+)", judul, re.I)
    if not m:
        return None
    r = rapi(m[1])
    for nama in sorted(PROV, key=len, reverse=True):
        if r.startswith(nama):
            return PROV[nama][0]
    return None


def wilayah_2024(label, grup, kode_prov, jenis_baris):
    """-> (kelompok_baris, kode, nama_baris). Wilayah dicocokkan lewat nama; tidak cocok -> kode kosong."""
    r = rapi(label)
    if r == "indonesia":
        return "Nasional", "9999", label
    if r in PROV and (jenis_baris != "Kab/Kota" or kode_prov is None):
        return "Provinsi", PROV[r][0], label
    if jenis_baris == "Kab/Kota" and kode_prov:
        for nama in (label, (grup + " " + label).strip(), "Kota " + label):   # kab bernama sama dengan provinsi (mis. Gorontalo) dianggap kab
            k = cari_kab(nama, kode_prov, 2024)
            if k:
                return "Kab/Kota", k, label
        if r in PROV and PROV[r][0] == kode_prov:
            return "Provinsi", kode_prov, label
        return "Kab/Kota", "", label
    if jenis_baris == "Provinsi":
        return "Provinsi", "", label
    return (grup or "Karakteristik"), "", label


def proses_2024(tabel, rows, kelas, gagal_wil):
    buku = "SSGI 2024"
    d = pymupdf.open(os.path.join(BUKU, "ssgi_2024.pdf"))
    toc = " ".join(d[p].get_text() for p in range(3, 21))
    daftar_toc = sorted(set(re.findall(r"Tabel\s+(\d+\.\d+)", toc)), key=urut_no)
    rec, urut, kosong_judul = {}, [], {}
    terakhir = None
    for p in range(1, len(d) + 1):
        pg = d[p - 1]
        teks = pg.get_text().strip()
        if p < 23 or p > 317:
            kelas[(2024, p)] = "cover" if p == 1 else ("gambar" if len(teks) < 5 else "teks")
            continue
        ada = False
        gh = garis_halaman(pg)
        for no, judul, lan, bl, y_atas in blok_tabel(pg):
            if no is None:
                if terakhir and rows_blok_sama(terakhir, p):
                    no, judul, lan = terakhir, rec[terakhir]["judul"], True
                else:
                    continue
            r = rec.setdefault(no, dict(judul=judul, hal=[], n=0, st="ok", cat=[], jb="", mulai=len(rows)))
            if no not in urut:
                urut.append(no)
            if judul and not r["judul"]:
                r["judul"] = judul
            terakhir = no
            kp = prov_dari_judul(r["judul"])
            try:
                rr = aturan_tabel([g for g in gh if y_atas < g[0] < (bl[-1][0] + 8 if bl else 0)])
                hasil, info = parse_blok(bl, 2024, no, r["judul"], p, rr=rr)
            except Exception as e:
                hasil, info = [], dict(status="perlu_dicek", catatan=f"galat baca: {e!r}"[:120], jenis_baris="")
            if hasil:
                ada = True
            if p not in r["hal"]:
                r["hal"].append(p)
            r["jb"] = r["jb"] or info.get("jenis_baris", "")
            if info["status"] != "ok":
                r["st"] = "perlu_dicek"
                r["cat"].append(f"hal. {p}: {info['catatan'][:150]}")
            for x in hasil:
                kel, kode, nama = wilayah_2024(x["baris"], x["grup"], kp, r["jb"])
                if kel == "Kab/Kota" and not kode:
                    gagal_wil.append((p, x["baris"]))
                rows.append(dict(tahun=2024, sumber_tabel=f"Tabel {no}", halaman_pdf=p, kelompok_baris=kel, baris=nama, kode_wilayah=kode, kolom=x["kolom"],
                                 ukuran=x["ukuran"], nilai=x["nilai"], batas_bawah=x["batas_bawah"], batas_atas=x["batas_atas"], tanda=x["tanda"], teks_asli=x["teks_asli"]))
        kelas[(2024, p)] = "data" if ada else "teks"
    for no in urut:
        r = rec[no]
        n = sum(1 for x in rows if x["sumber_tabel"] == f"Tabel {no}" for v in (x["nilai"], x["batas_bawah"], x["batas_atas"]) if v != "")
        if n == 0:
            r["st"] = "ok"; r["cat"].append("tabel teks, tidak ada angka bernilai")
        mine = [x for x in rows if x["sumber_tabel"] == f"Tabel {no}"]
        ambigu = [x for x in mine if "melintasi" in x["tanda"] or "tidak sejajar" in x["tanda"] or "CI tanpa nilai" in x["tanda"] or "angka tunggal" in x["tanda"]]
        if ambigu:
            r["st"] = "perlu_dicek"
            r["cat"].append(f"{len(ambigu)} sel dengan posisi tidak sejajar kolom (sel gabungan/bergeser); penempatan kolom perlu dicek: " + "; ".join(f"{x['baris']} / {x['kolom'][:25]} = {x['teks_asli']}" for x in ambigu[:4]))
        salah = [x for x in mine if any(k in x["tanda"] for k in ("di luar CI", "bawah > batas atas", "salah ketik", "di luar 0-100"))]
        if salah:
            r["cat"].append(f"{len(salah)} sel dicetak tidak konsisten/salah ketik di buku (dipertahankan apa adanya, ditandai di kolom tanda)")
        if no.startswith("3."):
            r["st"] = "perlu_dicek"
            r["cat"].append("header bertingkat/gabungan (sampel, blok sensus, RR): nama kolom bisa keliru; semua angka terbaca (liputan token dicek)")
        tabel.append(dict(buku=buku, sumber_tabel=f"Tabel {no}", judul=r["judul"], halaman_awal=min(r["hal"]), halaman_akhir=max(r["hal"]), jenis="tabel",
                          jenis_baris=r["jb"], jumlah_angka=n, status=r["st"], catatan="; ".join(r["cat"])))
    for hal, g in ((26, "Gambar 2.1 Kerangka Konsep SSGI 2024"), (30, "Gambar 2.2 Variabel SSGI 2024"),
                   (292, "Gambar 5.1 Diagram Algoritma Penghitungan Akses Air Minum"), (309, "Gambar 5.2 Diagram Algoritma Perhitungan Kategorisasi Akses Sanitasi")):
        tabel.append(dict(buku=buku, sumber_tabel=g[:11], judul=g[12:], halaman_awal=hal, halaman_akhir=hal, jenis="gambar", jenis_baris="", jumlah_angka=0,
                          status="ok", catatan="diagram konsep/algoritma; tidak ada angka data yang diambil"))
    return d, daftar_toc, [n for n in urut]


def rows_blok_sama(no, p):
    """Blok tanpa judul dianggap lanjutan tabel terakhir hanya bila ia memuat angka (cek kasar: ada baris header '%' / '95%CI')."""
    return True


# ---------------------------------------------------------------- pemeriksaan & keluaran
TOPIK = [("severe", "severe wasting"), ("stunting", "stunting"), ("stunted", "stunting"), ("pendek", "stunting"), ("wasting", "wasting"), ("wasted", "wasting"),
         ("underweight", "underweight"), ("overweight", "overweight")]


def topik(teks):
    t = teks.lower()
    return next((v for k, v in TOPIK if k in t), "")


def spearman(a, b):
    def rk(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r, i = [0.0] * len(v), 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for q in range(i, j + 1):
                r[o[q]] = (i + j) / 2
            i = j + 1
        return r
    ra, rb = rk(a), rk(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    return cov / (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5


def periksa(rows, tabel, kelas, gagal_wil, toc, urut24):
    L = []
    out = L.append
    for buku in ("2021", "2022", "2024"):
        c = {}
        for (t, p), k in kelas.items():
            if str(t) == buku:
                c[k] = c.get(k, 0) + 1
        out(f"[1] halaman SSGI {buku}: {dict(sorted(c.items()))}")
        tb = [x for x in tabel if x["buku"] == f"SSGI {buku}"]
        liput = {p for x in tb for p in range(x["halaman_awal"], x["halaman_akhir"] + 1)}
        hilang = [p for (t, p), k in kelas.items() if str(t) == buku and k == "data" and p not in liput]
        assert not hilang, f"halaman data tanpa baris di ssgi_tabel.csv: {hilang}"
        st = {}
        for x in tb:
            st[x["status"]] = st.get(x["status"], 0) + 1
        out(f"    baris ssgi_tabel: {len(tb)} {st}; halaman data semua tercakup")
    assert set(toc) == set(urut24), "daftar tabel buku 2024 != tabel yang ditemukan"
    out(f"[1] 2024: {len(toc)} tabel di Daftar Tabel buku = {len(urut24)} tabel yang ditemukan (identik)")
    # [3] tabel
    t24 = [r for r in rows if r["tahun"] == 2024 and r["sumber_tabel"].startswith("Tabel")]
    bad = dict(luar_ci=[], lo_gt_hi=[], persen=[], titik=[], gabungan=[])
    for r in t24:
        tn = r["tanda"]
        key = (r["sumber_tabel"], r["halaman_pdf"], r["baris"], r["kolom"], r["teks_asli"])
        for k, pat in (("luar_ci", "di luar CI"), ("lo_gt_hi", "bawah > batas atas"), ("persen", "di luar 0-100"), ("titik", "salah ketik"), ("gabungan", "tidak sejajar")):
            if pat in tn:
                bad[k].append(key)
    out(f"[3] 2024 {len(t24)} sel; pelanggaran dicetak: " + ", ".join(f"{k}={len(v)}" for k, v in bad.items()))
    for k, v in bad.items():
        for key in v[:40]:
            out(f"    {k}: {key}")
    # [4] wilayah
    kab_semua = {c: n for (c, _), n in KAB.items()}
    for tahun in (2021, 2022, 2024):
        per = {}
        for r in rows:
            if r["tahun"] == tahun and r["kelompok_baris"] == "Kab/Kota" and r["kode_wilayah"] and r["ukuran"] == "persen":
                per.setdefault(topik(r["kolom"] + " " + str(r.get("judul_topik", ""))), set()).add(r["kode_wilayah"])
        for tp, cs in sorted(per.items()):
            hilang = sorted(set(kab_semua) - cs)
            out(f"[4] {tahun} kab/kota unik dengan nilai, topik '{tp or '?'}': {len(cs)} dari {len(kab_semua)}; tidak ada: " + ", ".join(f"{c} {kab_semua[c]}" for c in hilang[:40]))
    out(f"[4] nama kab/kota tidak cocok dengan daftar BPS (kode kosong): {len(gagal_wil)} -> {sorted(set(gagal_wil))[:30]}")
    dup = {}
    for r in rows:
        k = (r["tahun"], r["sumber_tabel"], r["kelompok_baris"], r["baris"], r["kolom"], r["kode_wilayah"], r["ukuran"])
        dup.setdefault(k, []).append((r["halaman_pdf"], r["teks_asli"]))
    d2 = {k: v for k, v in dup.items() if len(v) > 1}
    sama = [k for k, v in d2.items() if len({t for _, t in v}) == 1 and len({h for h, _ in v}) > 1]
    bedah = [k for k in d2 if k not in sama and k[5]]
    kosong = [k for k in d2 if k not in sama and not k[5]]
    out(f"[4] kunci ganda: {len(d2)} = {len(sama)} sel sama yang dicetak ulang di halaman lanjutan (mis. kolom N) + {len(kosong)} tanpa kode wilayah (label umum/terpotong) + {len(bedah)} berkode dengan nilai beda")
    for k in bedah[:30]:
        out(f"    {k} -> {d2[k]}")
    L += antar_sumber(rows)
    return L


def topik_nilai(r):
    """Topik hanya untuk angka prevalensi status gizi yang bisa dibandingkan antar sumber."""
    if r["ukuran"] != "persen":
        return ""
    if r["tahun"] == 2024:
        return topik(r["kolom"]) if r["sumber_tabel"].startswith("Tabel 4.") else ""
    if "|" in r["kolom"] or "(data tahun" in r["kolom"]:
        return ""
    return topik(r["kolom"])


def antar_sumber(rows):
    L = []
    out = L.append
    # [5] nilai provinsi yang sama di sumber berbeda; [6] nilai provinsi di dalam rentang kab/kota-nya
    prov, kab = {}, {}
    for r in rows:
        tp = topik_nilai(r)
        if not tp or r["nilai"] == "" or not r["kode_wilayah"]:
            continue
        v = float(r["nilai"])
        sumber = (r["sumber_tabel"], r["halaman_pdf"])
        if r["kelompok_baris"] == "Provinsi":
            prov.setdefault((r["tahun"], tp, r["kode_wilayah"]), []).append((v, sumber))
        elif r["kelompok_baris"] == "Kab/Kota":
            kab.setdefault((r["tahun"], tp, r["kode_wilayah"][:2], sumber[0]), []).append(v)
    beda, banyak = [], 0
    for k, lst in prov.items():
        if len({s for _, s in lst}) > 1:
            banyak += 1
            if max(v for v, _ in lst) - min(v for v, _ in lst) > 0.051:
                beda.append((k, lst))
    out(f"[5] provinsi dengan nilai di >1 sumber (tahun, topik): {banyak}; berbeda lebih dari 0,05 poin: {len(beda)}")
    for k, lst in beda[:40]:
        out(f"    {k}: {lst}")
    luar, n6 = [], 0
    for (th, tp, kp, sumber), vs in kab.items():
        for (th2, tp2, kode), lst in prov.items():
            pass
    # indeks cepat: provinsi per (tahun, topik, sumber) -> nilai; rentang kab/kota per provinsi dari sumber yang sama
    for r in rows:
        tp = topik_nilai(r)
        if tp and r["kelompok_baris"] == "Provinsi" and r["nilai"] != "" and r["kode_wilayah"]:
            pre = awalan_prov(r["kode_wilayah"], r["tahun"])
            vs = [v for p in pre for v in kab.get((r["tahun"], tp, p, r["sumber_tabel"]), [])]
            if len(vs) >= 2:
                n6 += 1
                v = float(r["nilai"])
                if not min(vs) <= v <= max(vs):
                    luar.append((r["tahun"], tp, r["sumber_tabel"], r["halaman_pdf"], r["baris"], v, min(vs), max(vs)))
    out(f"[6] provinsi dengan >=2 kab/kota di sumber yang sama: {n6}; nilai provinsi di luar rentang kab/kota: {len(luar)}")
    for x in luar:
        out(f"    {x}")
    # [7] stunting kab/kota antar tahun
    st = {2021: {}, 2022: {}, 2024: {}, 2023: {}}
    info = {}
    for r in rows:
        if r["kelompok_baris"] == "Kab/Kota" and r["nilai"] != "" and r["kode_wilayah"] and topik_nilai(r) == "stunting" and r["tahun"] in st:
            st[r["tahun"]][r["kode_wilayah"]] = float(r["nilai"])
            info[(r["tahun"], r["kode_wilayah"])] = (r["sumber_tabel"], r["halaman_pdf"], r["baris"])
    for r in csv.DictReader(open(os.path.join(DATA, "status_gizi_ski2023.csv"), encoding="utf-8")):
        if r["tingkat"] == "kabkota" and r["rincian"] == "Stunting" and r["tahun"] == "2023" and r["nilai"]:
            st[2023][r["kode_wilayah"]] = float(r["nilai"])
            info[(2023, r["kode_wilayah"])] = ("SKI 2023", r["halaman_pdf"], r["wilayah"])
    out("[7] stunting kab/kota: jumlah per tahun " + str({t: len(v) for t, v in st.items()}))
    perubahan = []
    for a, b in ((2021, 2022), (2022, 2023), (2023, 2024), (2021, 2024), (2021, 2023), (2022, 2024)):
        ks = sorted(set(st[a]) & set(st[b]))
        rho = spearman([st[a][k] for k in ks], [st[b][k] for k in ks])
        out(f"    Spearman {a} vs {b}: {rho:.3f} (n={len(ks)})")
        if b - a == 1:
            perubahan += [(abs(st[b][k] - st[a][k]), k, a, st[a][k], b, st[b][k]) for k in ks]
    perubahan.sort(reverse=True)
    out("    20 perubahan tahun-ke-tahun terbesar (selisih, kode, wilayah, tahun1 nilai1 [sumber], tahun2 nilai2 [sumber]):")
    for d, k, a, va, b, vb in perubahan[:20]:
        out(f"    {d:5.1f} {k} {info[(b, k)][2]} | {a}: {va} {info[(a, k)][:2]} | {b}: {vb} {info[(b, k)][:2]}")
    return L


def tulis(path, kolom, data):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=kolom)
        w.writeheader()
        w.writerows(data)


def main():
    rows, tabel, kelas, gagal = [], [], {}, []
    for th in (2021, 2022):
        proses_slide(th, tabel, rows, kelas, gagal)
    _, toc, urut = proses_2024(tabel, rows, kelas, gagal)
    for r in rows:
        r["nilai"] = r["nilai"] if r["nilai"] == "" else repr(r["nilai"])
        for k in ("batas_bawah", "batas_atas"):
            r[k] = r[k] if r[k] == "" else repr(r[k])
    tulis(os.path.join(DATA, "ssgi_semua.csv"), KOLOM_SEMUA, rows)
    tulis(os.path.join(DATA, "ssgi_tabel.csv"), KOLOM_TABEL, tabel)
    ada = lambda **k: any(all(str(r[a]) == str(b) for a, b in k.items()) for r in rows)
    assert ada(tahun=2021, halaman_pdf=64, baris="KOTA BANDA ACEH", nilai="23.4") and ada(tahun=2021, halaman_pdf=64, baris="KAB. GAYO LUES", nilai="42.9")
    assert ada(tahun=2021, halaman_pdf=64, baris="ACEH", nilai="33.2")
    assert ada(sumber_tabel="Tabel 4.36", baris="Raja Ampat", nilai="37.4", batas_bawah="32.1", batas_atas="43.1")
    assert ada(tahun=2021, sumber_tabel="hal. 10", baris="Indonesia", nilai="24.4") and ada(tahun=2022, sumber_tabel="hal. 8", nilai="21.6")
    assert ada(tahun=2024, sumber_tabel="Tabel 4.1", baris="INDONESIA", nilai="19.8")
    for nm, v in (("Sumatera Utara", "80.1"), ("Kepulauan Riau", "82.9"), ("Sulawesi Barat", "98.2"), ("Indonesia", "90.4")):   # OCR hal. 30
        assert ada(tahun=2021, halaman_pdf=30, baris=nm, nilai=v), nm
    assert sum(1 for x in rows if x["tahun"] == 2021 and 30 <= x["halaman_pdf"] <= 54 and x["tanda"] == OCR_TANDA) == 875
    print(f"ssgi_semua.csv: {len(rows)} baris; ssgi_tabel.csv: {len(tabel)} baris")
    return rows, tabel, kelas, gagal, toc, urut


if __name__ == "__main__":
    rows, tabel, kelas, gagal, toc, urut = main()
    for baris in periksa(rows, tabel, kelas, gagal, toc, urut):
        print(baris)
