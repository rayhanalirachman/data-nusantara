"""Ambil SEMUA tabel dari buku SKI 2023 Dalam Angka (Kemenkes) ke CSV tidy.

python3 -I ambil_ski_semua.py   (butuh pymupdf)
  -> data/ski2023_semua.csv   satu baris per angka yang dicetak (nilai, batas CI, N)
  -> data/ski2023_tabel.csv   satu baris per tabel + status pemeriksaan

Buku: data/raw/ski_2023_dalam_angka.pdf. Kode wilayah dicocokkan lewat nama dengan data/pou_*.csv.
Cara baca: tabel buku digambar dengan garis horizontal tipis (aturan atas, bawah judul kolom, bawah data).
Garis itu memberi batas judul kolom bertingkat; kolom data diambil dari sebaran koordinat x kata angka.
"""
import csv, collections, difflib, os, re
import pymupdf

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PDF = os.path.join(DATA, "raw", "ski_2023_dalam_angka.pdf")
HAL_DAFTAR = range(8, 33)          # halaman daftar tabel
HAL_ISI = range(40, 966)
BAWAH = 770                        # di bawahnya footer halaman
RAPAT = 9.0                        # selisih y baris lanjutan label (baris biasa ~11,5)

CAP = re.compile(r"^\s*Tabel\s*(\d+)\s*\.\s*(\d+)\.?(?=\s|$)")
DEC = re.compile(r"^\d+([.,]\d+)+\*{0,3}$|^,\d+\*{0,3}$")
NAKUAT = re.compile(r"^N/?A\*{0,3}$")
INT = re.compile(r"^\d+\*{0,3}$")
BIL = r"(?:(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?|\d+\.\d+|[.,]\d+)"
VAL = re.compile(rf"^({BIL})\s*(\*{{0,3}})$")
CI = re.compile(rf"^({BIL})\s*(\*{{0,3}})\s*[-–—]\s*({BIL})\s*(\*{{0,3}})$")
VALCI = re.compile(rf"^({BIL}\s*\*{{0,3}})\s+({BIL}\s*\*{{0,3}}\s*[-–—]\s*{BIL}\s*\*{{0,3}})$")
VPCI = re.compile(rf"^({BIL})\s*(\*{{0,3}})\s*\(\s*({BIL})\s*(\*{{0,3}})\s*[-–—]\s*({BIL})\s*(\*{{0,3}})\s*\)\s*(\*{{0,3}})$")
RSD = re.compile(rf"^({BIL})\s*(\*{{0,3}})\s*\(\s*±\s*({BIL})\s*\)\s*(\*{{0,3}})$")
PM = re.compile(rf"^({BIL})\s*(\*{{0,3}})\s*[±]\s*({BIL})\s*(\*{{0,3}})$")
ANGKA = re.compile(r"\d+(?:[.,]\d+)*")
TERTIM = r"tetim|tertim|ter-? ?tim"
NA = re.compile(r"^(N/?A|[-–—])\s*(\*{0,3})$")

# Ejaan buku -> ejaan BPS (sama dengan ambil_ski.py), hanya untuk nama yang tidak cocok apa adanya.
EJAAN = {"toba": "tobasamosir", "kotapadangsidampuan": "kotapadangsidimpuan", "malangkepanjen": "malang", "mahakamhulu": "mahakamulu",
         "bangkabelitung": "kepbangkabelitung", "bolangmongondow": "bolaangmongondow", "bolaangmangondowutara": "bolaangmongondowutara", "kotamobagu": "kotakotamobagu",
         "sangihetalaud": "kepsangihe", "selayar": "kepselayar", "pangkajenekepulauan": "pangkajenedankepulauan", "pasangkayu": "mamujuutara",
         "keptanimbar": "malukutenggarabarat"}


def rapi(nama):
    n = re.sub(r"[^a-z]", "", nama.lower().replace("kabupaten ", ""))
    return re.sub(r"^kepulauan", "kep", n)


def tidy(t):
    t = re.sub(r"(\w)- (\w)", r"\1-\2", t)
    return " ".join(t.split())


# ---------------------------------------------------------------- baca halaman
def baris_halaman(pg):
    """kata -> baris visual (y dipusatkan); tiap kata dilengkapi penanda tebal"""
    tebal = [(s["bbox"], bool(s["flags"] & 16 or "Bold" in s["font"])) for b in pg.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"]]
    putar = [l["bbox"] for b in pg.get_text("dict")["blocks"] for l in b.get("lines", []) if abs(l["dir"][1]) > 0.7]
    ws = sorted((w for w in pg.get_text("words") if w[3] < BAWAH and w[1] > 15), key=lambda w: (w[1] + w[3]) / 2)
    L = []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if L and abs(L[-1]["y"] - yc) <= 3:
            L[-1]["w"].append(w); L[-1]["y"] += (yc - L[-1]["y"]) / len(L[-1]["w"])
        else:
            L.append({"y": yc, "w": [w]})
    for l in L:
        l["w"].sort(key=lambda w: w[0]); l["t"] = " ".join(w[4] for w in l["w"])
        xs = [(w[0] + w[2]) / 2 for w in l["w"]]
        l["tebal"] = [any(b[0] <= x <= b[2] and b[1] - 1 <= l["y"] <= b[3] + 1 and t for b, t in tebal) for x in xs]
        l["putar"] = [any(b[0] - 1 <= x <= b[2] + 1 and b[1] - 1 <= (w[1] + w[3]) / 2 <= b[3] + 1 for b in putar) for w, x in zip(l["w"], xs)]
    return L


def garis_halaman(pg):
    """garis horizontal tipis -> [(y, [(x0,x1),...])]"""
    s = []
    for dr in pg.get_drawings():
        r = dr["rect"]
        if r.height <= 2.5 and r.width >= 3 and dr.get("fill") and dr["fill"][0] < 0.3 and 20 < r.y0 and r.y1 < BAWAH:
            s.append(((r.y0 + r.y1) / 2, r.x0, r.x1))
    out = []
    for y, a, b in sorted(s):
        if out and abs(out[-1][0] - y) <= 1.6: out[-1][1].append((a, b))
        else: out.append([y, [(a, b)]])
    return [(y, sorted(x for x in sg if x[1] - x[0] > 3)) for y, sg in out if any(x[1] - x[0] > 3 for x in sg)]


def ujung(r): return min(a for a, b in r[1]), max(b for a, b in r[1])


def blok_halaman(pg):
    """satu blok per judul 'Tabel x.y' (judul + garis tabel + baris sampai judul berikutnya)"""
    L = baris_halaman(pg); R = garis_halaman(pg)
    caps = [(l["y"], m, i) for i, l in enumerate(L) for m in [CAP.match(l["t"])] if m and any(0 < r[0] - l["y"] < 90 for r in R)]
    out = []
    for k, (y, m, i) in enumerate(caps):
        y1 = caps[k + 1][0] - 1 if k + 1 < len(caps) else 9999
        rr = [r for r in R if y < r[0] < y1]
        ll = [l for l in L if y <= l["y"] <= y1]
        top = next((r[0] for r in aturan_tabel(rr)), None)
        judul = tidy(" ".join(l["t"] for l in ll if top and l["y"] < top))
        out.append(dict(no=f"{m[1]}.{m[2]}", judul=re.sub(r"^\s*Tabel\s*\d+\s*\.\s*\d+\.?\s*", "", judul), rules=rr, lines=ll, y0=y))
    return out


def aturan_tabel(rr):
    """buang garis rumus/narasi: ambil yang selebar garis terlebar dan berhimpit dengannya"""
    if not rr: return []
    w = max(rr, key=lambda r: ujung(r)[1] - ujung(r)[0]); a0, b0 = ujung(w); W = b0 - a0
    out = [r for r in rr if ujung(r)[0] >= a0 - 3 and ujung(r)[1] <= b0 + 3 and ujung(r)[1] - ujung(r)[0] >= 0.4 * W]
    while out and ujung(out[-1])[1] - ujung(out[-1])[0] < 0.9 * W: out.pop()
    return out


# ---------------------------------------------------------------- satu tabel
def kuat(t): return bool(DEC.match(t) or NAKUAT.match(t))


def frasa_putar(ws):
    """teks judul yang diputar 90 derajat: baris = lajur x, dibaca dari bawah ke atas, lajur dari kiri ke kanan"""
    lajur = []
    for w in sorted(ws, key=lambda w: (w[0] + w[2]) / 2):
        if lajur and (w[0] + w[2]) / 2 - lajur[-1][0] <= 3: lajur[-1][1].append(w)
        else: lajur.append([(w[0] + w[2]) / 2, [w]])
    t = tidy(" ".join(x[4] for _, l in lajur for x in sorted(l, key=lambda x: -x[1])))
    return (t, sum(c for c, _ in lajur) / len(lajur), min(w[1] for w in ws))


def frasa_sel(items):
    """kata-kata satu sel judul -> [(teks, pusat_x, y)]. Kata yang bersambung secara horizontal (celah < 8 pt) membentuk satu
    komponen; baris-baris dalam komponen disatukan (teks membungkus, rata tengah) bila pusatnya sejajar, bila tidak tiap baris sendiri."""
    res = [frasa_putar([w for w, p in items if p])] if any(p for _, p in items) else []
    ws = sorted((w for w, p in items if not p), key=lambda w: w[0]); komp = []
    for w in ws:
        for k in komp:
            if w[0] - max(x[2] for x in k) < 8 and w[2] > min(x[0] for x in k) - 8: k.append(w); break
        else: komp.append([w])
    gabung = True
    while gabung:                                   # gabungkan komponen yang saling bersambung setelah penambahan kata
        gabung = False
        for i in range(len(komp)):
            for j in range(i + 1, len(komp)):
                if min(w[0] for w in komp[j]) - max(w[2] for w in komp[i]) < 8 and max(w[2] for w in komp[j]) > min(w[0] for w in komp[i]) - 8:
                    komp[i] += komp.pop(j); gabung = True; break
            if gabung: break
    for k in komp:
        baris = []
        for w in sorted(k, key=lambda w: (w[1] + w[3]) / 2):
            if baris and abs((w[1] + w[3]) / 2 - baris[-1][0]) <= 3: baris[-1][1].append(w)
            else: baris.append([(w[1] + w[3]) / 2, [w]])
        pus = [(min(x[0] for x in b) + max(x[2] for x in b)) / 2 for _, b in baris]
        kiri = [min(x[0] for x in b) for _, b in baris]
        if max(pus) - min(pus) <= 14 or max(kiri) - min(kiri) <= 2: grup = [baris]
        else: grup = [[b] for b in baris]
        for g in grup:
            allw = [x for _, b in g for x in b]
            res.append((tidy(" ".join(x[4] for _, b in g for x in sorted(b, key=lambda x: x[0]))), (min(x[0] for x in allw) + max(x[2] for x in allw)) / 2, g[0][0]))
    return res


def jalur_kolom(ph, xc):
    """frasa judul yang menaungi kolom dengan pusat xc; bila satu baris judul pada sel terpecah jadi beberapa frasa, ambil yang terdekat"""
    per = collections.defaultdict(list)
    for i, s, t, c, y in ph:
        if s and s[0] - 1 <= xc <= s[1] + 1: per[(i, round(y / 3))].append((t, c))
    return [min(fr, key=lambda f: abs(f[1] - xc))[0] for _, fr in sorted(per.items())]


def murni(l, xL):
    """baris yang di zona data hanya berisi angka/tanda (bukan kalimat catatan kaki)"""
    return all(re.fullmatch(r"[\d.,*±()<>≥≤%/\-–—]+|N/?A\*{0,3}", w[4]) for w in l["w"] if (w[0] + w[2]) / 2 >= xL)


def baca_tabel(bk):
    """-> dict(kolom, jalur, baris, catatan_kaki, ...) atau str alasan gagal"""
    rr = aturan_tabel(bk["rules"]); L = bk["lines"]
    if len(rr) < 2: return "garis tabel kurang dari 2"
    y0 = rr[0][0]
    fd = next((l for l in L if l["y"] > y0 and sum(kuat(w[4]) for w in l["w"]) >= 2), None) or next((l for l in L if l["y"] > y0 and any(kuat(w[4]) for w in l["w"])), None)
    if not fd: return "tidak ada baris angka"
    hbi = max((i for i, r in enumerate(rr) if r[0] < fd["y"]), default=None)
    if hbi is None: return "tidak ada garis di atas baris angka pertama"
    hb = rr[hbi]
    last = fd["y"]                                               # berhenti bila ada celah >30pt (teks narasi di bawah tabel)
    for l in sorted((l for l in L if l["y"] > fd["y"] and any(kuat(w[4]) for w in l["w"])), key=lambda l: l["y"]):
        if l["y"] - last > 30 and sum(bool(re.fullmatch(r"[A-Za-z]{3,}[,.]?", w[4])) for w in l["w"]) >= 5: break
        last = l["y"]
    endy = rr[-1][0] if rr[-1][0] > last else last + 6          # tabel tanpa garis penutup
    xL = min(w[0] for l in L if hb[0] < l["y"] < endy for w in l["w"] if kuat(w[4])) - 0.5
    for l in L:                                                 # sel integer murni di kiri xL yang terpisah dari label
        if hb[0] < l["y"] < endy and any(kuat(w[4]) for w in l["w"]):
            ws = [w for w in l["w"] if (w[0] + w[2]) / 2 < xL]
            while len(ws) >= 2 and INT.match(ws[-1][4]) and ws[-1][0] - ws[-2][2] >= 8:
                xL = min(xL, ws[-1][0] - 0.5); ws.pop()
    # baris lanjutan tanpa desimal tepat di bawah baris data terakhir (mis. "10* 15* 85")
    for l in L:
        if endy - 6 <= l["y"] < endy + 14 and l["y"] > last and murni(l, xL) and sum(bool(INT.match(w[4]) or kuat(w[4])) for w in l["w"] if (w[0] + w[2]) / 2 >= xL) >= 2:
            endy = l["y"] + 6; last = l["y"]
    ekor = [l["t"] for l in L if l["y"] >= last + 14 and l["y"] > hb[0] and not l["t"].startswith("*") and sum(bool(kuat(w[4])) for w in l["w"]) >= 2]
    endy = min(endy, last + 14)                                 # teks narasi di bawah tabel bukan isi tabel
    body = [l for l in L if hb[0] < l["y"] < endy]
    foot = [l for l in L if l["y"] >= endy and l["y"] > hb[0]]
    isi = [l for l in body if murni(l, xL) and any(INT.match(w[4]) or kuat(w[4]) or NA.match(w[4]) for w in l["w"] if (w[0] + w[2]) / 2 >= xL)]
    iv = sorted((w[0] - (6 if re.fullmatch(r"[-–—]", w[4]) else 0), w[2] + (6 if re.fullmatch(r"[-–—]", w[4]) else 0)) for l in isi for w in l["w"] if (w[0] + w[2]) / 2 >= xL)
    cl = []
    for x0, x1 in iv:
        if cl and x0 - cl[-1][1] < 3.5: cl[-1][1] = max(cl[-1][1], x1)
        else: cl.append([x0, x1])
    # label dapat terdiri dari beberapa kolom (Provinsi | Kabupaten/Kota): batas dari garis atas
    lseg = [s for s in rr[0][1] if s[1] <= xL + 3] if len(rr[0][1]) > 1 else []
    lseg = lseg if len(lseg) > 1 else []
    baris = []
    for l in body:
        lab = [w for w in l["w"] if (w[0] + w[2]) / 2 < xL]
        cells = [[] for _ in cl]
        for w in l["w"]:
            xc = (w[0] + w[2]) / 2
            if xc >= xL and cl:
                j = min(range(len(cl)), key=lambda j: 0 if cl[j][0] - 1 <= xc <= cl[j][1] + 1 else min(abs(xc - cl[j][0]), abs(xc - cl[j][1])))
                cells[j].append(w[4])
        tb = [t for w, t in zip(l["w"], l["tebal"]) if (w[0] + w[2]) / 2 < xL]
        if lseg:
            teks = [tidy(" ".join(w[4] for w in lab if s[0] - 1 <= (w[0] + w[2]) / 2 <= s[1] + 1)) for s in lseg]
        else:
            teks = [tidy(" ".join(w[4] for w in lab))]
        baris.append(dict(y=l["y"], lab=teks, cells=[tidy(" ".join(c)) for c in cells], tebal=bool(tb) and all(tb)))
    # judul kolom bertingkat: tiap kata menempel pada sel yang batas atasnya garis terdekat di atasnya
    hr = [r for r in bk["rules"] if rr[0][0] - 0.5 <= r[0] <= hb[0] + 0.5]
    sel = {}
    for l in L:
        if not rr[0][0] < l["y"] < hb[0]: continue
        for w, pt in zip(l["w"], l["putar"]):
            xc = (w[0] + w[2]) / 2; yc = (w[1] + w[3]) / 2; key = None
            for i in range(len(hr) - 1, -1, -1):
                if hr[i][0] < yc:
                    s = [x for x in hr[i][1] if x[0] - 1 <= xc <= x[1] + 1]
                    if s: key = (i, s[0]); break
            sel.setdefault(key, []).append((w, pt))
    ph = []                                         # (indeks garis, (x0,x1) sel, teks, pusat x)
    for key, ws in sel.items():
        for t, c, y in frasa_sel(ws):
            ph.append((key[0] if key else -1, key[1] if key else None, t, c, y))
    ph.sort(key=lambda t: (t[0], t[4]))
    jalur = [jalur_kolom(ph, (x0 + x1) / 2) for x0, x1 in cl]
    labhead = [t[2] for t in ph if t[1] and t[1][1] <= xL + 3]
    lain = [t[2] for t in ph if not t[1]]
    tok = sum(len(ANGKA.findall(w[4])) for l in body if not l["w"][0][4].startswith("*") for w in l["w"] if (w[0] + w[2]) / 2 >= xL)
    return dict(ekor=ekor, tok=tok, cl=cl, xL=xL, jalur=jalur, labhead=labhead, baris=baris, foot=foot, hb=hb[0], endy=endy, nlab=len(lseg) or 1, tanpa_kolom=lain, ph=ph)


# ---------------------------------------------------------------- susun baris (label membungkus, judul kelompok)
def susun_baris(tb):
    """-> [dict(jenis='seksi'|'data', lab, sel, y, tebal)]; label yang membungkus (rata tengah) digabung"""
    it = tb["baris"]; n = len(it)
    ada = [any(r["cells"]) for r in it]
    idx = [i for i in range(n) if ada[i]]
    g = sorted(it[j]["y"] - it[i]["y"] for i, j in zip(idx, idx[1:]))
    thr = min(RAPAT, 0.8 * (g[len(g) // 2] if g else 12))
    ganda = tb["nlab"] > 1
    pasang = {}                                    # baris tanpa angka -> tetangga terdekat yang rapat
    for _ in range(0 if ganda else 3):
        for i in range(n):
            if ada[i] or i in pasang: continue
            c = [(abs(it[k]["y"] - it[i]["y"]), k) for k in (i - 1, i + 1) if 0 <= k < n and abs(it[k]["y"] - it[i]["y"]) <= thr and (ada[k] or k in pasang)]
            if c: pasang[i] = min(c)[1]
    milik = collections.defaultdict(list)
    for b, a in pasang.items():
        while a in pasang: a = pasang[a]
        milik[a].append(b)
    out, sek = [], None
    for i, r in enumerate(it):
        if i in pasang: continue
        if not ada[i]:
            if sek and r["y"] - sek["yt"] <= thr: sek["t"].append(r["lab"][0]); sek["yt"] = r["y"]
            else:
                if sek: out.append(dict(jenis="seksi", lab=tidy(" ".join(sek["t"])), sel=None, y=sek["y"], tebal=True))
                sek = dict(t=[r["lab"][0]], y=r["y"], yt=r["y"])
            continue
        if sek: out.append(dict(jenis="seksi", lab=tidy(" ".join(sek["t"])), sel=None, y=sek["y"], tebal=True)); sek = None
        lab = r["lab"] if ganda else tidy(" ".join(it[k]["lab"][0] for k in sorted(milik[i] + [i])))
        out.append(dict(jenis="data", lab=lab, sel=r["cells"], y=r["y"], tebal=r["tebal"]))
    if sek: out.append(dict(jenis="seksi", lab=tidy(" ".join(sek["t"])), sel=None, y=sek["y"], tebal=True))
    return out


# ---------------------------------------------------------------- sel -> angka
def ke_angka(s, titik_desimal):
    s = s.strip("* ")
    if "," in s: return float(s.replace(".", "").replace(",", "."))
    if not titik_desimal and re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+", s): return float(s.replace(".", ""))
    return float(s)


def ukuran_kolom(jalur, judul):
    j = " | ".join(jalur); leaf = jalur[-1] if jalur else ""
    if re.search(r"CI", leaf) and not re.search(TERTIM, j, re.I): return "ci"
    if re.search(TERTIM + r"|^N$|^n$", leaf, re.I) or re.search(TERTIM, j, re.I): return "n_tertimbang"
    if re.search(r"^s\.?d\.?$|simpangan", leaf, re.I): return "sd"
    if re.search(r"median", j, re.I): return "median"
    if re.search(r"rata|rerata|mean|x̄|x̅", j + " " + leaf, re.I) or re.match(r"\s*(rata|rerata)", judul, re.I): return "rerata"
    if "‰" in j or re.search(r"per mil|per 1\.?000", j + judul, re.I): return "permil"
    if "%" in j or re.match(r"\s*(proporsi|prevalensi|persentase|persen|distribusi|cakupan)", judul, re.I): return "persen"
    return "angka"


def maknai_kaki(foot):
    """baris catatan kaki berawalan * / ** / *** -> {tanda: arti}"""
    mk, cur, yp = {}, None, None
    for l in foot[:10]:
        t = l["t"]
        if yp is not None and l["y"] - yp > 16: break
        yp = l["y"]
        m = re.match(r"^\s*(\*{1,3})\s*:?\s*(.*)$", t)
        if m:
            cur = m[1]; mk[cur] = m[2].strip()
        elif cur and not re.match(r"^\d", t): mk[cur] = (mk[cur] + " " + t.strip()).strip()
    return {k: tidy(v) for k, v in mk.items()}


def baca_sel(t):
    """-> (jenis, ...) ; jenis: val ci valci vpci rsd pm na kosong lain"""
    t = t.strip()
    if not t: return ("kosong",)
    if m := VAL.match(t): return ("val", m[1], m[2])
    if m := CI.match(t): return ("ci", m[1], m[3], m[2] + m[4])
    if m := NA.match(t): return ("na", m[1], m[2])
    if m := VPCI.match(t): return ("vpci", m[1], m[3], m[5], m[2] + m[4] + m[6] + m[7])
    if m := RSD.match(t): return ("rsd", m[1], m[3], m[2] + m[4])
    if m := VALCI.match(t): return ("valci", m[1], m[2])
    if m := PM.match(t): return ("rsd", m[1], m[3], m[2] + m[4])
    return ("lain",)


def wilayah_peta():
    prov, kab = {}, {}
    for r in csv.DictReader(open(os.path.join(DATA, "pou_provinsi.csv"), encoding="utf-8")):
        if r["tingkat"] == "provinsi": prov[rapi(r["wilayah"])] = r["kode_wilayah"]
    for r in csv.DictReader(open(os.path.join(DATA, "pou_kabkota.csv"), encoding="utf-8")):
        kab[r["kode_wilayah"][:2], rapi(r["wilayah"])] = r["kode_wilayah"]
    return prov, kab


ALIAS_PROV = {"kepbabel": "kepbangkabelitung", "sulawesigorontalo": "gorontalo", "daerahistimewayogyakarta": "diyogyakarta", "dkijakarta": "dkijakarta", "diyogjakarta": "diyogyakarta", "kalimanatanutara": "kalimantanutara"}


def kode_prov(nama, prov):
    n = rapi(nama).replace("sumatra", "sumatera")
    return prov.get(ALIAS_PROV.get(n, EJAAN.get(n, n)))


def proses_tabel(bk, hal, prov, kab):
    """-> (info_tabel, baris_csv)"""
    tb = baca_tabel(bk)
    info = dict(tabel=bk["no"], judul=bk["judul"], bab=bk["no"].split(".")[0], halaman_awal=hal, halaman_akhir=hal, jenis_baris="lainnya",
                jumlah_kolom=0, jumlah_angka=0, status="ok", catatan=[])
    if isinstance(tb, str):
        info["status"] = "perlu_dicek"; info["catatan"].append("gagal dibaca: " + tb); return info, [], None
    lh = tb["labhead"][-1] if tb["labhead"] else ""
    rows = susun_baris(tb)
    data_rows = [r for r in rows if r["jenis"] == "data"]
    lbl = lambda r: r["lab"][-1] if isinstance(r["lab"], list) else r["lab"]
    nama = [lbl(r) for r in data_rows if lbl(r) and not re.match(r"(indonesia|total)", lbl(r), re.I)]
    if nama and sum(kode_prov(x, prov) is not None for x in nama) >= 0.5 * len(nama): g0 = "Provinsi"
    elif re.match(r"Kab", lh, re.I): g0 = "Kab/Kota"
    else:
        g0 = lh
        if re.match(r"Pro[vp]insi", lh, re.I):
            g0 = "Karakteristik"; info["catatan"].append("kepala kolom pertama tertulis Provinsi tetapi barisnya bukan provinsi")
    info["jenis_baris"] = g0 if g0 in ("Provinsi", "Kab/Kota", "Karakteristik") else "lainnya"
    jal, cl = [list(j) for j in tb["jalur"]], tb["cl"]
    dr = [r for r in rows if r["jenis"] == "data"]               # label terpotong ("...BUM" + "D") dengan N di baris tengah: gabung ke baris sebelumnya
    for a, b in zip(dr, dr[1:]):
        if isinstance(b["lab"], str) and 0 < len(b["lab"]) <= 2 and sum(bool(c.strip()) for c in b["sel"]) == 1 and any(not c.strip() for c in a["sel"]):
            a["sel"] = [x if x.strip() else y for x, y in zip(a["sel"], b["sel"])]; a["lab"] += b["lab"]; rows.remove(b)
            info["catatan"].append(f"label terpotong digabung: {a['lab']}")
    bonus = 0
    while True:                                                       # baris judul yang bocor ke badan tabel (mis. "< | 2.500 gr ...", "% | 95% CI") jadi tingkat judul kolom
        d0 = next((r for r in rows if r["jenis"] == "data"), None)
        if not d0 or not any(c.strip() for c in d0["sel"]) or any(baca_sel(c)[0] not in ("lain", "kosong") or re.search(r"\d,\d", c) for c in d0["sel"]): break
        for j, c in enumerate(d0["sel"]):
            t = ((d0["lab"] if isinstance(d0["lab"], str) else "") + " " + c).strip() if j == 0 else c.strip()
            if t and j < len(jal): jal[j].append(t)
        bonus += sum(len(ANGKA.findall(c)) for c in d0["sel"]); rows.remove(d0); info["catatan"].append("baris judul kolom di badan tabel dipindah ke judul kolom")
    info["jumlah_kolom"] = len(cl)
    ada = collections.Counter(tuple(j) for j in jal)
    for j in range(1, len(jal)):                                      # judul kembar (mis. "N tertimbang" per kelompok): ikut kelompok kolom di kirinya
        if ada[tuple(jal[j])] > 1 and jal[j]:
            jal[j] = jal[j - 1][:-1] + [jal[j][-1]]; info["catatan"].append(f"judul kolom {j + 1} diturunkan dari kolom di kirinya") if "diturunkan" not in " ".join(info["catatan"]) else None
    jal = [[x for i, x in enumerate(j[:-2]) if not re.fullmatch(r"N\s*Te-?r?-?\s*tim-?\s*bang|Provinsi|Karakteristik", x, re.I)] + j[-2:] for j in jal]
    uk = [ukuran_kolom(j, bk["judul"]) for j in jal]
    ada = collections.Counter((" | ".join(j), u) for j, u in zip(jal, uk))
    if any(v > 1 for v in ada.values()):                 # judul kolom kembar: beri nomor urut kolom
        jal = [j + [f"(kolom ke-{i + 1})"] if ada[(" | ".join(j), u)] > 1 else j for i, (j, u) in enumerate(zip(jal, uk))]
        info["catatan"].append("judul kolom kembar di buku, diberi nomor urut kolom")
    if any(not j for j in jal): info["catatan"].append("kolom tanpa judul: " + str([i for i, j in enumerate(jal) if not j]))
    mk = maknai_kaki(tb["foot"])
    hasil, stray, salah = [], [], []
    prov_ctx, kel, g_aktif = None, None, g0
    judul_prov = re.search(r"Provinsi\s+([A-Za-z .]+?)\s*,?\s*SKI", bk["judul"])
    for r in rows:
        if r["jenis"] == "seksi":
            kel = r["lab"]; continue
        lab = r["lab"]
        if isinstance(lab, list):                                  # label bertingkat (Provinsi | Kab/Kota)
            if lab[0]: prov_ctx = lab[0]
            lab = lab[-1]
        isi = [c for c in r["sel"] if c]
        if r["tebal"] and lab and not re.match(r"(indonesia|total)\b", lab, re.I) and len(isi) <= max(1, len(r["sel"]) // 3):
            kel = lab; r = dict(r, nyasar=True)                    # judul kelompok yang kejatuhan angka (kesalahan cetak)
        grup = kel if kel is not None else g_aktif
        kode = ""
        if re.match(r"(indonesia|total indonesia)\s*$", lab, re.I):
            grup, kode = "Indonesia", "9999"
        elif g0 == "Provinsi" and kode_prov(lab, prov):
            grup, kode = "Provinsi", kode_prov(lab, prov)
        elif g0 == "Kab/Kota" and kel is None:
            pk = kode_prov(prov_ctx, prov) if prov_ctx else (kode_prov(judul_prov[1].strip(), prov) if judul_prov else None)
            if pk and r is data_rows[-1] and not prov_ctx and lab and kode_prov(lab, prov) == pk:
                grup, kode = "Provinsi", pk
            elif pk:
                n = rapi(lab); kode = kab.get((pk[:2], EJAAN.get(n, n))) or ""
        hasil.append((r, grup, lab, kode))
    # sel -> angka
    out = []; pakai = bonus
    desimal = {}
    for j in range(len(cl)):
        sels = [baca_sel(r["sel"][j]) for r, *_ in hasil]
        desimal[j] = uk[j] in ("persen", "permil") or any(s[0] == "val" and re.fullmatch(r"\d+\.\d{1,2}|\d+\.\d{4,}|0\.\d{3}", s[1]) for s in sels) \
            and not any(s[0] == "val" and "," in s[1] for s in sels)
        v = [s[1] for s in sels if s[0] == "val"]
        if uk[j] in ("persen", "angka") and v and all(re.fullmatch(r"\d{1,3}(\.\d{3})*", x) for x in v) and any(len(x) > 3 for x in v) and sum(len(x) > 3 for x in v) > len(v) / 2:
            uk[j] = "n_tertimbang"; info["catatan"].append(f"kolom {j + 1}: angka bulat besar tanpa judul N, dibaca sebagai N tertimbang")
        if uk[j] == "n_tertimbang": desimal[j] = False
    lihat = collections.Counter()
    for r, grup, lab, kode in hasil:
        if not lab.strip(): lab = "(tanpa label di buku)"; info["catatan"].append("ada baris tanpa label di buku (kemungkinan total)")
        lihat[(grup, lab)] += 1
        if lihat[(grup, lab)] > 1:                       # label kembar di tabel yang sama (mis. salah cetak nama provinsi)
            lab = f"{lab} (baris cetak ke-{lihat[(grup, lab)]})"
            info["catatan"].append(f"label baris kembar: {lab}")
        sel = r["sel"]; j = 0
        while j < len(sel):
            t = sel[j]; ty = baca_sel(t)
            if ty[0] == "kosong": j += 1; continue
            kol = " | ".join(jal[j]); u = uk[j]; d = desimal[j]
            fig = []                                               # (ukuran, nilai, lo, hi, tanda)
            teks = t; pakai += len(ANGKA.findall(t))
            if ty[0] == "val":
                lo = hi = ""; tanda = {ty[2]}
                if j + 1 < len(sel) and baca_sel(sel[j + 1])[0] == "ci" and u not in ("ci", "n_tertimbang"):
                    c = baca_sel(sel[j + 1]); lo, hi = ke_angka(c[1], d), ke_angka(c[2], d); tanda.add(c[3]); teks = t + " | " + sel[j + 1]; pakai += len(ANGKA.findall(sel[j + 1])); j += 1
                nilai = ke_angka(ty[1], d)
                if u == "n_tertimbang":                    # N harus bilangan bulat; bentuk lain = salah cetak buku
                    if re.fullmatch(r"\d{1,3}(,\d{3})+", ty[1]): nilai = float(ty[1].replace(",", "")); tanda.add("pemisah ribuan tercetak koma (salah cetak buku)")
                    elif not re.fullmatch(r"\d{1,3}(\.\d{3})*|\d+", ty[1]): nilai = ""; tanda.add("N tidak lazim, nilai tidak diambil (salah cetak buku)"); salah.append((lab, kol, t))
                fig.append((u, nilai, lo, hi, tanda))
            elif ty[0] == "valci":
                v = baca_sel(ty[1]); c = baca_sel(ty[2])
                fig.append((u, ke_angka(v[1], d), ke_angka(c[1], d), ke_angka(c[2], d), {v[2], c[3]}))
            elif ty[0] == "vpci":
                fig.append((u, ke_angka(ty[1], d), ke_angka(ty[2], d), ke_angka(ty[3], d), set(ty[4])))
            elif ty[0] == "ci":
                fig.append(("ci_saja", "", ke_angka(ty[1], d), ke_angka(ty[2], d), {ty[3]}))
            elif ty[0] == "rsd":
                fig += [("rerata", ke_angka(ty[1], d), "", "", set(ty[3])), ("sd", ke_angka(ty[2], d), "", "", set())]
            elif ty[0] == "na":
                fig.append((u, "", "", "", {ty[2] or ty[1]}))
            else:
                if re.fullmatch(r"[\d.,*()\-–—±<>\s]+", t): salah.append((lab, kol, t)); fig.append((u, "", "", "", {"tidak terbaca (angka tercetak rusak)"}))
                else: stray.append((lab, kol, t)); j += 1; continue
            for fu, v, lo, hi, tanda in fig:
                tanda.discard("")
                tm = [mk.get(x, x) for x in sorted(tanda)]
                if ty[0] == "na" and not tm: tm = ["N/A"]
                if r.get("nyasar"): tm.append("angka nyasar di baris judul kelompok (kesalahan cetak buku)")
                out.append([bk["no"], hal, grup, lab, kode, kol, fu, v, lo, hi, "; ".join(tm), teks])
            j += 1
    info["jumlah_angka"] = len(out)
    info["sisa_token"] = tb["tok"] - pakai
    if info["sisa_token"]: info["status"] = "perlu_dicek"; info["catatan"].append(f"{info['sisa_token']} token angka belum masuk CSV")
    if salah: info["catatan"].append(f"salah cetak: {len(salah)} sel tidak terbaca, mis. {salah[0]}")
    if stray: info["status"] = "perlu_dicek"; info["catatan"].append(f"{len(stray)} sel tidak terbaca, mis. {stray[0]}")
    return info, out, dict(tb=tb, hasil=hasil, mk=mk)


# ---------------------------------------------------------------- daftar tabel (cek cakupan)
def baca_daftar(doc):
    ent, cur = [], None
    for p in HAL_DAFTAR:
        for l in doc[p - 1].get_text("text", sort=True).split("\n"):
            s = l.strip()
            if not s or s == "DAFTAR TABEL" or re.match(r"Survei Kesehatan Indonesia Tahun 2023 \| [ivxl]+$", s): continue
            m = re.match(r"Tabel\s+(\d+)\.\s*(\d+)\.?\s+(.*)", s)
            if m: cur = [f"{m[1]}.{m[2]}", m[3]]; ent.append(cur)
            elif cur: cur[1] += " " + s
    out = []
    for no, t in ent:
        m = re.match(r"(.*?)[\s.…]{3,}(\d+)\s*$", t)
        out.append((no, tidy(m[1]) if m else tidy(t), int(m[2]) if m else None))
    return out


def cocokkan(daftar, isi):
    """daftar: [(no,judul,hal)], isi: {no: judul}. -> (hilang, ekstra, salah_nomor[(no_daftar,no_buku,judul)])"""
    norm = lambda t: re.sub(r"[^a-z0-9]", "", re.sub(r",?\s*SKI\s*2023", "", t, flags=re.I).lower())
    mirip = lambda x, y: difflib.SequenceMatcher(None, norm(x), norm(y)).ratio() if norm(x)[:40] != norm(y)[:40] else 1.0
    sisa = dict(isi); salah, hilang = [], []
    ragu = []
    for no, j, _ in daftar:
        if no in sisa and mirip(j, sisa[no]) >= 0.6: sisa.pop(no)
        else: ragu.append((no, j))
    for no, j in ragu:                                   # nomor beda: cari judul paling mirip di bab yang sama
        c = [(mirip(j, t), n) for n, t in sisa.items() if n.split(".")[0] == no.split(".")[0]]
        if c and max(c)[0] >= 0.75: r, n = max(c); salah.append((no, n, j)); sisa.pop(n)
        else: hilang.append((no, j))
    return hilang, sorted(sisa), salah


def cek_silang(semua, tabel):
    """cek 6: INDONESIA di tabel provinsi vs tabel karakteristik pasangannya; jumlah N provinsi vs N nasional"""
    idn = collections.defaultdict(dict); n_prov = collections.defaultdict(float); n_nas = {}
    for r in semua:
        t, kol, u, v = r[0], r[5], r[6], r[7]
        if v == "": continue
        if r[4] == "9999": idn[t][(kol, u)] = v
        if r[2] == "Provinsi" and r[4] not in ("", "9999") and u == "n_tertimbang": n_prov[(t, kol)] += v
    sama = beda = 0; contoh = []; selisih = []
    for t in n_prov:
        nas = idn[t[0]].get((t[1], "n_tertimbang"))
        if nas: selisih.append((t[0], t[1][:40], n_prov[t], nas, n_prov[t] - nas))
    byk = {t["tabel"]: t for t in tabel}
    for a, ta in byk.items():
        b = a.split(".")[0] + "." + str(int(a.split(".")[1]) + 1)
        if ta["jenis_baris"] == "Provinsi" and b in byk and byk[b]["jenis_baris"] == "Karakteristik" and byk[b]["judul"][:30] == ta["judul"][:30]:
            for kk, v in idn[a].items():
                if kk in idn[b]:
                    if abs(idn[b][kk] - v) < 1e-9: sama += 1
                    else: beda += 1; contoh.append((a, b, kk[0][:50], v, idn[b][kk]))
    return sama, beda, contoh, selisih


# ---------------------------------------------------------------- pemeriksaan
def periksa(info, rows, lap):
    """CI, rentang persen, jumlah 100; mengisi catatan tabel dan laporan"""
    luar, urut, rentang = [], [], []
    for r in rows:
        tabel, _, grup, lab, kode, kol, u, v, lo, hi = r[:10]
        if lo != "" and hi != "" and lo > hi: urut.append(r)
        if v != "" and lo != "" and hi != "" and not lo - 1e-9 <= v <= hi + 1e-9: luar.append(r)
        if u == "persen" and any(x != "" and not 0 <= x <= 100 for x in (v, lo, hi)): rentang.append(r)
    for nama, daftar in (("nilai di luar CI", luar), ("CI bawah > atas", urut), ("persen di luar 0-100", rentang)):
        if daftar:
            info["catatan"].append(f"{len(daftar)} baris {nama} (tercetak demikian)")
            lap[nama] += [(r[0], r[2], r[3], r[5], r[11]) for r in daftar]
    # jumlah kategori (hanya petunjuk): kolom persen satu induk judul; pilih kedalaman induk yang paling sering berjumlah ~100
    piv = collections.defaultdict(dict)
    for r in rows:
        if r[6] == "persen" and r[7] != "" and r[8] == "" and r[2] != "Indonesia": piv[(r[2], r[3])][r[5]] = r[7]
    kols = {k for v in piv.values() for k in v}
    if len(kols) < 2: return
    best = None
    for d in range(0, 4):
        sums = []
        for key, v in piv.items():
            g = collections.defaultdict(list)
            for k, x in v.items(): g[tuple(k.split(" | ")[:d])].append(x)
            sums += [(key, kk, sum(x)) for kk, x in g.items() if len(x) >= 2]
        if sums:
            ok = sum(abs(t - 100) <= 1.5 for _, _, t in sums) / len(sums)
            if best is None or ok > best[0]: best = (ok, d, sums)
    if best and best[0] >= 0.8:
        info["jumlah100"] = f"{best[0]:.2f}"
        lap["jumlah!=100"] += [(info["tabel"], k[0], k[1], " | ".join(kk), round(t, 1)) for k, kk, t in best[2] if abs(t - 100) > 1.5]
    else: info["jumlah100"] = "-" if not best else f"{best[0]:.2f}"


def cek_wilayah(info, rows, lap):
    """tabel provinsi: 38 provinsi + Indonesia, tanpa duplikat"""
    if info["jenis_baris"] != "Provinsi": return
    nama = {r[3] for r in rows if r[2] == "Provinsi"}; kode = {r[4] for r in rows if r[2] == "Provinsi"}
    ada9999 = any(r[4] == "9999" for r in rows)
    if len(kode - {""}) != 38 or not ada9999 or "" in kode:
        info["catatan"].append(f"provinsi {len(kode - {''})} kode, Indonesia {'ada' if ada9999 else 'tidak ada'}, tanpa kode {sum(1 for r in rows if r[2] == 'Provinsi' and not r[4])} baris")
        lap["provinsi_tak_lengkap"].append(info["tabel"])
        if "" in kode: info["status"] = "perlu_dicek"       # kurang dari 38 tapi semua berkode = buku memang tidak memuatnya


def main():
    doc = pymupdf.open(PDF)
    prov, kab = wilayah_peta()
    semua, tabel, lap = [], [], collections.defaultdict(list)
    for p in HAL_ISI:
        for bk in blok_halaman(doc[p - 1]):
            info, rows, _ = proses_tabel(bk, p, prov, kab)
            if rows:
                periksa(info, rows, lap); cek_wilayah(info, rows, lap)
            semua += rows; tabel.append(info)
    # cakupan terhadap daftar tabel
    daftar = baca_daftar(doc)
    hilang, ekstra, salah = cocokkan(daftar, {t["tabel"]: t["judul"] for t in tabel})
    # nama kelompok baku: ejaan yang paling sering muncul
    cnt = collections.Counter(r[2] for r in semua); baku = {}
    for g, c in cnt.most_common(): baku.setdefault(re.sub(r"\W", "", g.lower()), g)
    for r in semua: r[2] = baku[re.sub(r"\W", "", r[2].lower())]
    kunci = collections.Counter((r[0], r[2], r[3], r[5], r[6]) for r in semua)
    dobel = {k: v for k, v in kunci.items() if v > 1}
    cek = dict(hilang=hilang, ekstra=ekstra, salah=salah, dobel=dobel, lap=lap, daftar=daftar)
    return semua, tabel, cek


def tulis(semua, tabel):
    with open(os.path.join(DATA, "ski2023_semua.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow("tabel halaman_pdf kelompok_baris baris kode_wilayah kolom ukuran nilai batas_bawah batas_atas tanda teks_asli".split())
        w.writerows(semua)
    with open(os.path.join(DATA, "ski2023_tabel.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow("tabel judul bab halaman_awal halaman_akhir jenis_baris jumlah_kolom jumlah_angka status catatan".split())
        for t in tabel:
            w.writerow([t[k] for k in "tabel judul bab halaman_awal halaman_akhir jenis_baris jumlah_kolom jumlah_angka status".split()] + ["; ".join(t["catatan"])])


if __name__ == "__main__":
    semua, tabel, cek = main()
    tulis(semua, tabel)
    st = collections.Counter(t["status"] for t in tabel)
    print(len(tabel), "tabel;", len(semua), "baris; status", dict(st))
    print("daftar tabel:", len(cek["daftar"]), "| hilang", cek["hilang"], "| ekstra", cek["ekstra"], "| salah nomor", cek["salah"])
    print("kunci ganda:", len(cek["dobel"]))
    for k, v in cek["lap"].items(): print(k, len(v), v[:3])
    sama, beda, contoh, selisih = cek_silang(semua, tabel)
    besar = [x for x in selisih if abs(x[4]) > max(50, 0.001 * x[3])]
    print("silang INDONESIA prov vs karakteristik: sama", sama, "beda", beda, contoh[:5])
    print("jumlah N provinsi vs N nasional:", len(selisih), "pasang;", len(besar), "selisih >0,1%/50:", besar[:5])
    # cek 7: bab 15 sama dengan data_status_gizi (ground truth buatan ambil_ski.py)
    gt = {(r["kode_wilayah"], r["rincian"]): tuple(float(r[c] or "nan") for c in ("nilai", "batas_bawah", "batas_atas"))
          for r in csv.DictReader(open(os.path.join(DATA, "status_gizi_ski2023.csv"), encoding="utf-8")) if r["var_id"] == "SKI 2023 Bab 15"}
    mine = collections.defaultdict(set)
    for r in semua:
        if r[0].startswith("15.") and r[6] == "persen" and r[4]:
            for k in ("Stunting", "Wasting", "Underweight", "Overweight"):
                if k in r[5]: mine[(r[4], k)].add(tuple(x if x != "" else float("nan") for x in r[7:10]))
    beda = [k for k, v in gt.items() if k in mine and not any(all(a == b or (a != a and b != b) for a, b in zip(x, v)) for x in mine[k])]
    print("bab 15 vs status_gizi_ski2023.csv:", len(gt), "baris acuan;", sum(k in mine for k in gt), "ada; beda", len(beda), "; tak ada:", sorted(k for k in gt if k not in mine)[:4])
    assert not beda, beda[:3]
    assert [t["tabel"] for t in tabel if t["sisa_token"]] == ["2.4"], "ada angka yang tidak masuk CSV"
    uji = [r for r in semua if r[0] == "14.112" and r[4] == "9999" and "Severely" in r[5] and r[6] == "persen"]
    print("uji 14.112 INDONESIA:", [(r[5], r[7], r[8], r[9]) for r in uji][:3])
    assert [(r[7], r[8], r[9]) for r in uji][:1] == [(5.7, 5.6, 5.9)], "nilai uji 14.112 salah"
