#!/usr/bin/env python3
"""Kependudukan (demografi) dari BPS WebAPI: tabel dinamis domain 0000 (var) dan tabel statis (statictable).
Memakai ambil_bps.py. Hanya MENAMBAH berkas baru dan baris katalog; berkas lain, diagnostik.json tidak disentuh.
Aturan: hanya angka primer (jumlah, luas); turunan (kepadatan, rasio jenis kelamin, ketergantungan, laju, netto) tidak diambil,
kecuali indikator resmi yang tidak bisa dihitung dari angka yang disimpan (TFR, CBR, CDR, ASFR, migrasi risen, % perkotaan).
  BPS_API_KEY_FILE=/path/key python3 ambil_bps_demografi.py ambil
  python3 ambil_bps_demografi.py cek"""
import csv, html, json, os, re, sys, time
from collections import defaultdict
from datetime import date
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ambil_bps as B

# ------------------------------------------------------------------ tabel dinamis (domain 0000)
D = []
def add(kode, var, nama, seri, **kw): D.append(dict(kode=kode, var=var, nama=nama, seri=seri, **kw))
_SP = "Satuan tidak tertulis di API (Orang)."
add("penduduk_sp2020_umur_provinsi", 2135, "Penduduk hasil SP2020 laki-laki menurut provinsi dan kelompok umur", "Sensus Penduduk 2020 (SP2020) (tabel 2135)", jk="Laki-laki", satuan="Orang",
    catatan="Rincian = 'Laki-laki | kelompok umur' (00-04 ... 95+, Tidak Diketahui, Jumlah). Nasional (9999) dan 38 provinsi.")
add("penduduk_sp2020_umur_provinsi", 2137, "Penduduk hasil SP2020 perempuan menurut provinsi dan kelompok umur", "Sensus Penduduk 2020 (SP2020) (tabel 2137)", jk="Perempuan", satuan="Orang",
    catatan="Rincian = 'Perempuan | kelompok umur'. Nasional (9999) dan 38 provinsi.")
_K = ("Proyeksi hasil SP2020 (sama dengan var 2790 yang sudah ada di penduduk_kabkota.csv, tetapi dipilah jenis kelamin). Rincian = 'jenis kelamin | kelompok umur' (TOTAL = jumlah terbitan). "
      "Memuat nasional, provinsi dan kab/kota; kab/kota Papua dengan kode lama (91xx, 94xx) dan baru (92xx, 95xx-97xx) sama-sama ada, lihat catatan_tujuan5.md.")
add("penduduk_kabkota_jk", 2791, "Penduduk laki-laki menurut kab/kota dan kelompok umur (proyeksi SP2020)", "Proyeksi hasil SP2020", jk="Laki-laki", satuan="Jiwa", catatan=_K)
add("penduduk_kabkota_jk", 2792, "Penduduk perempuan menurut kab/kota dan kelompok umur (proyeksi SP2020)", "Proyeksi hasil SP2020", jk="Perempuan", satuan="Jiwa", catatan=_K)
add("penduduk_supas2025_nasional", 2777, "Penduduk menurut kelompok umur dan jenis kelamin, nasional (SUPAS 2025)", "SUPAS 2025", wil="nasional",
    catatan="Nasional saja; rincian = 'kelompok umur | jenis kelamin' (Total termasuk). Penduduk per provinsi SUPAS 2025 ada di penduduk_provinsi.csv (var 2781).")
add("rumah_tangga_provinsi", 153, "Banyaknya rumah tangga menurut provinsi", "Estimasi/proyeksi/SUPAS/sensus, basis berganti per tahun (tabel 153)", rincian0="Rumah tangga",
    catatan="Tahun 2000-2016 (tidak semua tahun; 2011-2012 tidak ada). Basis berbeda per tahun, lihat catatan BPS: 2002 estimasi, 2003 proyeksi, 2004 estimasi SP2000, 2005 SUPAS 2005, 2010 SP2010, 2015 SUPAS 2015, dst. Tidak ada 2017 ke atas.")
add("migrasi_provinsi", 156, "Migrasi seumur hidup menurut provinsi (masuk, keluar)", "Sensus 1971-2010 dan SUPAS 1985-2015 (tabel 156)", drop=r"netto",
    catatan="Migrasi seumur hidup: provinsi tempat tinggal berbeda dengan provinsi lahir. Rincian = Migrasi Masuk / Migrasi Keluar; Migrasi Netto (= masuk - keluar) tidak diambil karena turunan.")
add("migrasi_internasional_nasional", 2804, "Angka migrasi internasional (masuk, keluar, net), hasil SUPAS 2025", "SUPAS 2025 (tabel 2804)", wil="nasional",
    catatan="Nasional; satuan Persen per BPS (tidak tertulis per berapa penduduk). 'Net' adalah selisih dua baris lain; disimpan karena BPS menerbitkannya dan angka dasar tidak ada.")
add("tfr_provinsi", 1399, "Angka kelahiran total (TFR) menurut provinsi (SDKI)", "SDKI 2012 dan 2017 (tabel 1399)", satuan="Anak per perempuan", rincian0="TFR")
add("tfr_provinsi", 2801, "Angka kelahiran total (TFR) menurut provinsi (SUPAS 2025)", "SUPAS 2025 (tabel 2801)", satuan="Anak per perempuan", rincian0="TFR")
add("tfr_kabkota", 2802, "Angka kelahiran total (TFR) menurut kab/kota (SUPAS 2025)", "SUPAS 2025 (tabel 2802)", satuan="Anak per perempuan", rincian0="TFR",
    catatan="Memuat baris provinsi dan kab/kota (552 wilayah).")
add("tfr_nasional", 1400, "TFR menurut kelompok pengeluaran, nasional (SDKI)", "SDKI 2012 dan 2017 (tabel 1400)", wil="nasional", satuan="Anak per perempuan")
add("tfr_nasional", 1401, "TFR menurut daerah tempat tinggal, nasional (SDKI)", "SDKI 2012 dan 2017 (tabel 1401)", wil="nasional", satuan="Anak per perempuan")
add("asfr_provinsi", 1397, "Angka kelahiran perempuan 15-19 tahun menurut provinsi (SDKI)", "SDKI 2012 dan 2017 (tabel 1397; tabel 1353 judulnya sama, tidak diambil ulang)", rincian0="15-19", satuan="Per 1.000 perempuan 15-19",
    catatan="Satuan tidak tertulis di API.")
add("asfr_provinsi", 2803, "Angka kelahiran menurut kelompok umur ibu dan provinsi (SUPAS 2025)", "SUPAS 2025 (tabel 2803)", satuan="Per 1.000 perempuan")
add("asfr_nasional", 1398, "Angka kelahiran perempuan 15-19 tahun menurut daerah tempat tinggal, nasional (SDKI)", "SDKI 2012 dan 2017 (tabel 1398)", wil="nasional", satuan="Per 1.000 perempuan 15-19",
    catatan="Satuan tidak tertulis di API.")
add("cbr_cdr_provinsi", 2808, "Angka kelahiran kasar (CBR) menurut provinsi (SUPAS 2025)", "SUPAS 2025 (tabel 2808)", satuan="Per 1.000 penduduk", rincian0="CBR")
add("cbr_cdr_provinsi", 2809, "Angka kematian kasar (CDR) menurut provinsi (SUPAS 2025)", "SUPAS 2025 (tabel 2809)", satuan="Per 1.000 penduduk", rincian0="CDR")

# ------------------------------------------------------------------ tabel statis (dikutip dari HTML tabel BPS)
S = {}  # id -> dict(kode, nama, seri, satuan, catatan)
def adds(i, kode, nama, seri, satuan="", catatan=""): S[i] = dict(kode=kode, nama=nama, seri=seri, satuan=satuan, catatan=catatan)
adds(1267, "penduduk_sensus_provinsi", "Penduduk hasil sensus dan SUPAS menurut provinsi, 1971-2010", "Sensus 1971/1980/1990/2000/2010 dan SUPAS 1995", "Jiwa",
     "Tabel statis. Kolom tahun 1971, 1980, 1990, 1995 (SUPAS), 2000, 2010. Provinsi yang belum ada tertulis '-' dan dilewati. Catatan BPS: termasuk penghuni tidak tetap. SP2020 ada di penduduk_provinsi.csv (var 2131).")
adds(1274, "penduduk_proyeksi_sp2010_provinsi", "Proyeksi penduduk menurut provinsi 2010-2035 (basis SP2010), per 5 tahun", "Proyeksi Penduduk 2010-2035 (basis SP2010)", "Ribu jiwa",
     "Tabel statis, hanya tahun 2010, 2015, 2020, 2025, 2030, 2035 (tidak tahunan). Pertengahan tahun. Baris agregat 'Pulau ...' dilewati. Seri tersendiri, berbeda dari proyeksi SUPAS 2015 (var 1886) dan SP2020 (2790).")
adds(1276, "perkotaan_provinsi", "Persentase penduduk daerah perkotaan hasil proyeksi menurut provinsi 2010-2035 (basis SP2010), per 5 tahun", "Proyeksi Penduduk 2010-2035 (basis SP2010)", "Persen",
     "Tabel statis, hanya 2010, 2015, 2020, 2025, 2030, 2035. Proyeksi, bukan hasil sensus. Angka penduduk perkotaan/perdesaan (jumlah) tidak tersedia di domain nasional.")
adds(1366, "luas_wilayah", "Luas daerah dan jumlah pulau menurut provinsi, 2000-2016", "Kemendagri via Statistik Indonesia (tabel statis 1366)", "km2",
     "Tabel statis, hanya provinsi (34 provinsi, belum ada provinsi Papua baru) dan Indonesia; tahun 2000, 2002-2007, 2009, 2010, 2012-2016. Rincian 'Luas daerah' (km2) dan 'Jumlah pulau' (hanya 2009 ke atas). Persentase terhadap luas Indonesia dilewati (turunan). Luas kab/kota tidak tersedia seragam: lihat inventaris_domain_provinsi.csv.")
adds(1273, "migrasi_risen_provinsi", "Migrasi risen (5 tahun lalu) menurut provinsi, 1980-2015", "Sensus 1980/1990/2000/2010 dan SUPAS 1985/1995/2005/2015", "Orang",
     "Tabel statis. Migrasi masuk dan keluar; migrasi neto (= masuk - keluar) tidak diambil. Sel '1)'...'9)' (provinsi belum terbentuk / tidak tercakup) dilewati. SP2020/SUPAS 2025 tidak ada di tabel ini.")
adds(2210, "tfr_provinsi", "TFR menurut provinsi, sensus 1971-2020 (SP2020 hasil Long Form)", "Sensus 1971-2010 dan Long Form SP2020", "Anak per perempuan", "Tabel statis. Tahun = tahun sensus.")
adds(2212, "cbr_cdr_provinsi", "Angka kelahiran kasar (CBR) menurut provinsi, sensus 1990-2020", "Sensus 1990-2010 dan Long Form SP2020", "Per 1.000 penduduk", "Tabel statis. Tahun = tahun sensus. CDR (kematian kasar) tidak ada di tabel sensus; hanya SUPAS 2025 (var 2809).")
adds(2214, "asfr_provinsi", "Angka kelahiran menurut kelompok umur ibu (ASFR) menurut provinsi, sensus 1971-2020", "Sensus 1971-2010 dan Long Form SP2020", "Per 1.000 perempuan", "Tabel statis. Tahun = tahun sensus; rincian = kelompok umur ibu.")
adds(2211, "tfr_kabkota", "TFR hasil Long Form SP2020 menurut provinsi/kab/kota, 2020", "Long Form SP2020", "Anak per perempuan",
     "Tabel statis, 2020. Nama dicocokkan ke kode wilayah (kode lama Papua 91xx/94xx karena struktur 2020). Baris provinsi dan nasional ikut.")
adds(2213, "cbr_kabkota", "Angka kelahiran kasar (CBR) hasil Long Form SP2020 menurut provinsi/kab/kota, 2020", "Long Form SP2020", "Per 1.000 penduduk", "Tabel statis, 2020. Pencocokan nama seperti tfr_kabkota.")
adds(2215, "asfr_kabkota", "ASFR hasil Long Form SP2020 menurut provinsi/kab/kota, 2020", "Long Form SP2020", "Per 1.000 perempuan", "Tabel statis, 2020; rincian = kelompok umur ibu. Pencocokan nama seperti tfr_kabkota.")

KODES = list(dict.fromkeys([c["kode"] for c in D] + [s["kode"] for s in S.values()]))
KP = os.path.join(B.DATA, "katalog.csv")
STURL = B.BASE + "view/model/statictable/domain/0000/lang/ind/id/{id}"


def _decode(cfg, d, diag, _asli=B.decode):
    rows = _asli(cfg, d, diag)
    if cfg.get("drop"): rows = [r for r in rows if not re.search(cfg["drop"], r[3], re.I)]
    for r in rows:
        if cfg.get("jk"): r[3] = f"{cfg['jk']} | {r[3]}"
        if not r[3] and cfg.get("rincian0"): r[3] = cfg["rincian0"]
        r[3] = r[3].strip()
    return rows
B.decode = _decode


# ------------------------------------------------------------------ pembantu tabel statis
def sel(r): return [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S | re.I)]
def tabel_statis(i):
    f = os.path.join(B.RAW, f"static_{i}.json")
    d = B.api(f"view/model/statictable/domain/0000/lang/ind/id/{i}", f"static_{i}.json") if not os.path.exists(f) else json.load(open(f))
    assert d, f"gagal unduh tabel statis {i}"
    return [sel(r) for r in re.findall(r"<tr.*?</tr>", d["data"]["table"], re.S | re.I)], d["data"]
ALIAS = {"BENKULU": "BENGKULU", "BANGKABELITUNG": "KEPBANGKABELITUNG", "KOTAPADANGSIDEMPUAN": "KOTAPADANGSIDIMPUAN", "KOTAMAKASSAR": "KOTAMAKASAR", "MAHAKAMHULU": "MAHAKAMULU"}
def norm(s):
    k = re.sub(r"[^A-Z]", "", s.upper().replace("KEPULAUAN", "KEP"))
    return ALIAS.get(k, k)
def num(s):
    s = s.strip().replace(" ", " ")
    if not s or s in ("-", "–") or not re.search(r"\d", s) or re.fullmatch(r"\d\)", s): return None
    if re.fullmatch(r"\d{1,3}( \d{3})+(,\d+)?", s) or re.fullmatch(r"\d{1,3}(\.\d{3})+", s): s = s.replace(" ", "").replace(".", "")  # pemisah ribuan
    s = s.replace(",", ".")
    try: return B.angka(s)
    except Exception: return None

def prov_kode():
    P = {}
    for r in B.baca("penduduk_provinsi"): P[norm(r["wilayah"])] = (r["kode_wilayah"], r["wilayah"], r["tingkat"])
    P[norm("Indonesia")] = ("9999", "Indonesia", "nasional")
    return P

def baris_prov(rows, P, kol0=0):
    """Baris tabel provinsi: kembalikan (kode, wilayah, tingkat, sel_sisa); nama tak dikenal ke daftar tak_cocok."""
    out, tak = [], []
    for r in rows:
        if len(r) <= kol0 + 1: continue
        k = norm(r[kol0])
        if k in P: out.append((P[k], r[kol0 + 1:]))
        elif k and not re.match(r"(Sumber|Catatan|Provinsi|Tahun|Source|SP\d|LF|\d)", r[kol0], re.I): tak.append(r[kol0])
    return out, tak

def parse_statis(i):
    rows, meta = tabel_statis(i); P = prov_kode(); out = []; tak = []
    def push(pk, rinc, th, v):
        if v is not None: out.append([pk[0], pk[1], pk[2], rinc, th, "Tahun", v, S[i]["seri"], f"s{i}"])
    if i in (1267, 1274, 1276):
        hdr = next(r for r in rows if len(r) >= 6 and all(re.fullmatch(r"\d{4}", c) for c in r))
        pr, tak = baris_prov([r for r in rows if r is not hdr], P)
        for pk, v in pr:
            for th, x in zip(hdr, v): push(pk, "Jumlah" if i != 1276 else "Persentase penduduk perkotaan", int(th), num(x))
    elif i == 1366:
        hdr = next(r for r in rows if r[:1] == ["Provinsi"]); yrs = [int(c) for c in hdr[2:]]
        pr, tak = baris_prov(rows, P)
        for pk, v in pr:  # v = [ibu kota, 14 sel (7 pasang luas/persen: 2000-2007), 30 sel (3 tiga-sel 2009-2012 + 4 blok 2013-2016 berisi sel kosong)]
            pr_, rest = v[1:15], v[15:]
            for k in range(7): push(pk, "Luas daerah", yrs[k], num(pr_[2 * k]))
            if len(rest) >= 29:
                for y, li, pi in zip(yrs[7:], (0, 3, 6, 10, 15, 20, 25), (2, 5, 8, 13, 18, 23, 28)):
                    push(pk, "Luas daerah", y, num(rest[li])); push(pk, "Jumlah pulau", y, num(rest[pi]))
            else: tak.append(f"{pk[1]} (baris pendek)")
    elif i == 1273:
        bag = None; pr = []
        for r in rows:
            if r and r[0].startswith("Migrasi Masuk"): bag = "Migrasi risen masuk"
            elif r and r[0].startswith("Migrasi Keluar"): bag = "Migrasi risen keluar"
            elif r and r[0].startswith("Migrasi Neto"): bag = None
            elif bag and r and r[0].isdigit() and len(r) > 2:
                k = norm(r[1])
                if k in P:
                    for th, x in zip((1980, 1985, 1990, 1995, 2000, 2005, 2010, 2015), r[2:]): push(P[k], bag, th, num(x))
                else: tak.append(r[1])
    elif i in (2210, 2212):
        pr, tak = baris_prov(rows, P, kol0=1)
        yrs = (1971, 1980, 1990, 2000, 2010, 2020) if i == 2210 else (1990, 2000, 2010, 2020)
        for pk, v in pr:
            for th, x in zip(yrs, v): push(pk, "TFR" if i == 2210 else "CBR", th, num(x))
    elif i == 2214:
        pr, tak = baris_prov(rows, P, kol0=1); ages = ("15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49")
        for pk, v in pr:
            for j, x in enumerate(v[:42]): push(pk, ages[j % 7], (1971, 1980, 1990, 2000, 2010, 2020)[j // 7], num(x))
    elif i in (2211, 2213, 2215):
        kab = {}
        for r in B.baca("penduduk_kabkota"):
            if r["tingkat"] == "kabkota": [kab.setdefault((r["kode_wilayah"][:2], norm(n)), r["kode_wilayah"]) for n in r["wilayah"].split(" / ")]
        pnames = [(P[k][0], k) for k in sorted(P, key=lambda k: P[k][0]) if P[k][2] == "provinsi" and P[k][0] not in ("9200", "9500", "9600", "9700")]
        ages = ("15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49")
        cur = None; nxt = 0; ses = [r for r in rows[4:] if len(r) >= 2 and r[0]]
        for r in ses:
            k = norm(r[0])
            if k == "INDONESIA": cur = None; kode, nm, tk = "9999", "Indonesia", "nasional"
            elif nxt < len(pnames) and k == pnames[nxt][1]: cur = pnames[nxt][0]; nxt += 1; kode, nm, tk = cur, P[k][1], "provinsi"
            elif cur and (cur[:2], k) in kab: kode = kab[(cur[:2], k)]; nm = r[0]; tk = "kabkota"
            else:
                if re.search(r"\d", "".join(r[1:])): tak.append(r[0])
                continue
            pk = (kode, nm, tk)
            if i == 2215:
                for a, x in zip(ages, r[1:8]): push(pk, a, 2020, num(x))
            else: push(pk, "TFR" if i == 2211 else "CBR", 2020, num(r[1]))
    S[i]["tak_cocok"] = tak
    return out, meta


def ambil():
    B.KEY = B._key()
    if not B.KEY: sys.exit("Set BPS_API_KEY_FILE")
    os.makedirs(B.RAW, exist_ok=True)
    ada = {r[0] for r in list(csv.reader(open(KP, encoding="utf-8")))[1:]}
    hari = date.today().isoformat(); baru = []
    for kode in KODES:
        if kode in ada: print("lewati (sudah di katalog)", kode); continue
        rows_k = []; kat_k = []
        for cfg in [c for c in D if c["kode"] == kode]:
            rows, diag = B.ambil_cfg(cfg)
            if rows is None: print("GAGAL", kode, cfg["var"]); continue
            ths = sorted({r[4] for r in rows}); catat = [cfg.get("catatan", "")]
            if diag["kosong"]: catat.append("Tahun terdaftar tanpa data: " + ",".join(diag["kosong"]))
            if diag["gagal"]: catat.append("Tahun gagal diunduh: " + ",".join(diag["gagal"]))
            if diag["tidak_cocok"]: catat.append(f"{len(diag['tidak_cocok'])} berkas-tahun: kunci cocok != isi datacontent")
            if diag["bukan_angka"]: catat.append(f"{diag['bukan_angka']} nilai bukan angka dilewati")
            kat_k.append([kode, cfg["nama"], cfg["var"], diag["judul"], cfg.get("satuan") or diag["satuan"],
                          "+".join(sorted({r[2] for r in rows})), ths[0] if ths else "", ths[-1] if ths else "", len(rows),
                          "; ".join(sorted({r[7] for r in rows})), " ".join(c for c in catat if c),
                          f"{B.BASE}list/model/data/lang/ind/domain/0000/var/{cfg['var']}/th/{{th_id}}", hari])
            rows_k += rows
            print(f"{kode} var {cfg['var']}: {len(rows)} nilai, {ths[0] if ths else '-'}-{ths[-1] if ths else '-'}", flush=True)
        for i, s in S.items():
            if s["kode"] != kode: continue
            rows, meta = parse_statis(i)
            if not rows: print("GAGAL statis", i); continue
            ths = sorted({r[4] for r in rows}); catat = [s["catatan"]]
            if s["tak_cocok"]: catat.append(f"{len(s['tak_cocok'])} nama tidak cocok/dilewati: " + "; ".join(s["tak_cocok"][:12]))
            kat_k.append([kode, s["nama"], f"s{i}", re.sub(r"\s+", " ", meta["title"]).strip(), s["satuan"], "+".join(sorted({r[2] for r in rows})),
                          ths[0], ths[-1], len(rows), s["seri"], " ".join(c for c in catat if c), STURL.format(id=i), hari])
            rows_k += rows
            print(f"{kode} statis {i}: {len(rows)} nilai, {ths[0]}-{ths[-1]}; tak cocok {len(s['tak_cocok'])} {s['tak_cocok'][:6]}", flush=True)
        if rows_k:
            rows_k.sort(key=lambda r: (str(r[8]), r[7], r[0], r[3], r[4], r[5]))
            with open(os.path.join(B.DATA, f"{kode}.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f); w.writerow(B.COLS); w.writerows(rows_k)
            baru += kat_k
    if baru:
        with open(KP, "a", newline="", encoding="utf-8") as f: csv.writer(f).writerows(baru)  # hanya menambah
    if B.GAGAL: print("Permintaan gagal:", [g[0] for g in B.GAGAL])


# ------------------------------------------------------------------ cek
def pct(a, b): return 100 * (a - b) / b if b else float("nan")
def cek():
    tot = 0
    print("== 1. duplikat dan numerik")
    for kode in KODES:
        R = B.baca(kode); tot += len(R)
        ks = [(r["kode_wilayah"], r["rincian"], r["tahun"], r["periode"], r["seri"], r["var_id"]) for r in R]
        assert len(ks) == len(set(ks)), f"duplikat di {kode}"
        for r in R: float(r["nilai"])
        print(f"OK {kode}: {len(R)} baris, var {sorted({r['var_id'] for r in R})}, tahun {min(int(r['tahun']) for r in R)}-{max(int(r['tahun']) for r in R)}")

    print("== 2. penduduk SP2020 menurut umur: laki + perempuan = jumlah (var 2131); jumlah kelompok umur = Jumlah")
    U = {(r["kode_wilayah"], r["rincian"]): float(r["nilai"]) for r in B.baca("penduduk_sp2020_umur_provinsi")}
    P2131 = {(r["kode_wilayah"], r["rincian"]): float(r["nilai"]) for r in B.baca("penduduk_provinsi") if r["var_id"] == "2131"}
    w = sorted({k[0] for k in U}); sel_ = 0; buruk = []
    for k in w:
        l, p = U[(k, "Laki-laki | Jumlah")], U[(k, "Perempuan | Jumlah")]
        for jk, v in (("Laki-laki", l), ("Perempuan", p)):
            s = sum(x for (kk, rr), x in U.items() if kk == k and rr.startswith(jk + " | ") and not rr.endswith("Jumlah"))
            if abs(s - v) > 1: buruk.append((k, jk, s, v))
        ref = P2131.get((k, "Jumlah"))
        if ref is not None and abs(l + p - ref) > 1: sel_ += 1; buruk.append((k, "L+P vs 2131", l + p, ref))
    print(f"  {len(w)} wilayah; kasus selisih > 1 jiwa: {len(buruk)} {buruk[:6]}")
    print(f"  nasional SP2020 (2135+2137): {U[('9999','Laki-laki | Jumlah')] + U[('9999','Perempuan | Jumlah')]:,.0f}")

    print("== 3. penduduk kab/kota menurut jenis kelamin (2791, 2792) vs jumlah terbitan (var 2790 di penduduk_kabkota.csv)")
    JK = B.baca("penduduk_kabkota_jk"); T = {}
    for r in JK: T[(r["kode_wilayah"], r["tahun"], r["rincian"], r["tingkat"])] = float(r["nilai"])
    A = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("penduduk_kabkota") if r["rincian"] == "TOTAL"}
    sm = defaultdict(float)
    for r in JK:
        if r["rincian"].endswith("| TOTAL"): sm[(r["kode_wilayah"], r["tahun"])] += float(r["nilai"])
    d = sorted((abs(v - A[k]), k, v, A[k]) for k, v in sm.items() if k in A)
    print(f"  {len(d)} pasangan wilayah-tahun; selisih mutlak maks {d[-1][0]:.1f} {d[-1][1:]}; > 1 jiwa: {sum(1 for x in d if x[0] > 1)}; tanpa pasangan di 2790: {len(set(sm) - set(A))}")
    # jumlah kelompok umur = TOTAL
    S_ = defaultdict(float); TT = {}
    for r in JK:
        key = (r["kode_wilayah"], r["tahun"], r["rincian"].split(" | ")[0])
        if r["rincian"].endswith("| TOTAL"): TT[key] = float(r["nilai"])
        else: S_[key] += float(r["nilai"])
    e = sorted((abs(S_[k] - TT[k]), k) for k in TT if k in S_)
    print(f"  jumlah 16 kelompok umur vs TOTAL: {len(e)} kasus, selisih maks {e[-1][0]:.1f} {e[-1][1]}; > 1: {sum(1 for x in e if x[0] > 1)}")

    print("== 4. kab/kota vs provinsi per tahun (total L+P, 2791+2792); provinsi vs nasional")
    tot_ = {k: v for k, v in sm.items()}
    prov = {k: v for k, v in tot_.items() if k[0].endswith("00") and k[0] != "9999"}
    nas = {k[1]: v for k, v in tot_.items() if k[0] == "9999"}
    kab = defaultdict(float)
    for (kw, th), v in tot_.items():
        if not kw.endswith("00"): kab[(kw[:2] + "00", th)] += v
    g = sorted((pct(kab[k], prov[k]), k) for k in prov if k in kab)
    bad = [(round(x[0], 3), x[1]) for x in g if abs(x[0]) > 0.01]
    print(f"  {len(g)} provinsi-tahun; selisih relatif (%) min {g[0][0]:.4f}, maks {g[-1][0]:.4f}; |selisih| > 0.01%: {len(bad)} {bad[:12]}")
    print("   (Papua: kab/kota kode lama dan baru ada bersamaan, jumlah per awalan kode dua digit memuat baris ganda atau struktur lama)")
    BARU = ("9200", "9500", "9600", "9700")  # provinsi Papua baru; 9100 dan 9400 di var 2790-2792 masih berstruktur lama (mencakup provinsi baru)
    for th in sorted(nas):
        sp = sum(v for (kw, t), v in prov.items() if t == th); sl = sum(v for (kw, t), v in prov.items() if t == th and kw not in BARU)
        print(f"  {th}: jumlah 38 provinsi {sp:,.0f} vs nasional {nas[th]:,.0f}, selisih {sp - nas[th]:,.0f} (= jumlah 4 provinsi baru {sp - sl:,.0f}); tanpa 4 provinsi baru: selisih {sl - nas[th]:,.0f}")

    print("== 5. tumpang tindih dengan berkas penduduk yang sudah ada")
    PP = {(r["kode_wilayah"], r["tahun"], r["var_id"]): float(r["nilai"]) for r in B.baca("penduduk_provinsi") if r["rincian"] == "Jumlah"}
    for va, vb, th, f in (("1886", "2131", "2020", 1.0), ("1886", "2790", "2020", 1.0), ("2781", "2790", "2025", 1.0), ("2131", "2790", "2020", 1.0)):
        a = {k[0]: v * (1000 if k[2] == "1886" else 1) for k, v in PP.items() if k[2] == va and k[1] == th}
        b = {k[0]: v for k, v in PP.items() if k[2] == vb and k[1] == th} if vb != "2790" else {k[0]: v for k, v in A.items() if k[1] == th and k[0].endswith("00")}
        dd = sorted((pct(a[k], b[k]), k) for k in a if k in b and k != "9999" and not (va == "2781" and k[:2] in ("91", "92", "94", "95", "96", "97")))
        if dd: print(f"  var {va} vs {vb} tahun {th}: {len(dd)} provinsi, selisih % min {dd[0][0]:.2f} {dd[0][1]}, maks {dd[-1][0]:.2f} {dd[-1][1]}, median {dd[len(dd)//2][0]:.2f} (basis berbeda, wajar beda)")
    n1274 = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("penduduk_proyeksi_sp2010_provinsi")}
    nas1975 = {r["tahun"]: float(r["nilai"]) for r in B.baca("penduduk_nasional")}
    print(f"  1274 nasional 2010 {n1274[('9999','2010')]:,.1f} ribu vs penduduk_nasional (var 1975) 2010 {nas1975['2010']:,.1f}; 2015 {n1274[('9999','2015')]:,.1f} vs {nas1975['2015']:,.1f}; 2020 {n1274[('9999','2020')]:,.1f} vs {nas1975['2020']:,.1f} (1975 basis SUPAS2015/SP2020, bukan SP2010)")
    for th in ("2015", "2020"):
        a = {k[0]: v for k, v in n1274.items() if k[1] == th}
        b = {k[0]: v for k, v in PP.items() if k[1] == th and k[2] == "1886"}
        dd = sorted((pct(a[k], b[k]), k) for k in a if k in b and k != "9999")
        print(f"  1274 (SP2010) vs 1886 (SUPAS2015) tahun {th}: {len(dd)} provinsi, selisih % min {dd[0][0]:.2f} maks {dd[-1][0]:.2f} (basis berbeda)")
    c1267 = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("penduduk_sensus_provinsi")}
    dd = sorted((pct(n1274[(k[0], "2010")] * 1000, v), k[0]) for k, v in c1267.items() if k[1] == "2010" and (k[0], "2010") in n1274)
    print(f"  sensus 2010 (1267) vs proyeksi SP2010 tahun 2010 (1274): {len(dd)} provinsi, selisih % min {dd[0][0]:.2f} maks {dd[-1][0]:.2f} {dd[0][1]} {dd[-1][1]} (sensus 15 Mei vs pertengahan Juni)")
    print(f"  provinsi di 1267 tahun 2010: {sum(1 for k in c1267 if k[1]=='2010' and k[0]!='9999')}; jumlah provinsi vs Indonesia: {sum(v for k,v in c1267.items() if k[1]=='2010' and k[0]!='9999'):,.0f} vs {c1267[('9999','2010')]:,.0f}")

    print("== 6. nasional 2010 dan 2020 vs sensus")
    print(f"  SP2010 {c1267[('9999','2010')]:,.0f} (237,6 juta) OK: {abs(c1267[('9999','2010')] - 237_641_326) < 1}")
    n2020 = U[('9999', 'Laki-laki | Jumlah')] + U[('9999', 'Perempuan | Jumlah')]
    print(f"  SP2020 {n2020:,.0f} (270,2 juta) OK: {abs(n2020 - 270_203_917) < 1}")
    print("  jumlah provinsi vs Indonesia di 1267 (semua tahun sensus):", {th: round(sum(v for k, v in c1267.items() if k[1] == th and k[0] != "9999") - c1267.get(("9999", th), 0)) for th in sorted({k[1] for k in c1267})})

    print("== 7. pertumbuhan tahunan wajar (flag > +5% atau < -2%)")
    flag = []
    for (kw, th), v in sorted(tot_.items()):
        p = tot_.get((kw, str(int(th) - 1)))
        if p and (pct(v, p) > 5 or pct(v, p) < -2): flag.append((kw, th, round(pct(v, p), 2)))
    print(f"  penduduk_kabkota_jk (total, 2021-2026): {len(flag)} kasus {flag[:20]}")
    fl = []; q = {(r["kode_wilayah"], int(r["tahun"])): float(r["nilai"]) for r in B.baca("penduduk_provinsi") if r["var_id"] == "1886" and r["rincian"] == "Jumlah"}
    for (kw, th), v in sorted(q.items()):
        if (kw, th - 1) in q and (pct(v, q[(kw, th - 1)]) > 5 or pct(v, q[(kw, th - 1)]) < -2): fl.append((kw, th, round(pct(v, q[(kw, th - 1)]), 2)))
    print(f"  penduduk_provinsi var 1886 (2015-2020): {len(fl)} kasus {fl}")
    RT = {(r["kode_wilayah"], int(r["tahun"])): float(r["nilai"]) for r in B.baca("rumah_tangga_provinsi")}
    ths = sorted({k[1] for k in RT}); print("  rumah tangga tahun:", ths)
    fl = []
    for (kw, th), v in sorted(RT.items()):
        p = RT.get((kw, th - 1))
        if p and (pct(v, p) > 5 or pct(v, p) < -2): fl.append((kw, th, round(pct(v, p), 1)))
    print(f"  rumah tangga y/y (hanya tahun berurutan): {len(fl)} kasus {fl[:15]}")
    fl = []
    for kw in {k[0] for k in RT}:
        ys = sorted(t for (k, t) in RT if k == kw)
        for a, b in zip(ys, ys[1:]):
            g_ = (RT[(kw, b)] / RT[(kw, a)]) ** (1 / (b - a)) - 1
            if g_ * 100 > 5 or g_ * 100 < -2: fl.append((kw, a, b, round(g_ * 100, 1)))
    print(f"  rumah tangga laju per tahun antar tahun tersedia: {len(fl)} kasus {sorted(fl)[:15]}")
    RTn = {(r['kode_wilayah'], r['tahun']): float(r['nilai']) for r in B.baca("rumah_tangga_provinsi")}
    for th in ("2010", "2013", "2016"):
        s = sum(v for (k, t), v in RTn.items() if t == th and k != "9999"); print(f"  rumah tangga {th}: jumlah provinsi {s:,.0f} vs Indonesia {RTn.get(('9999', th), 0):,.0f} (ribu)")

    MG = defaultdict(float)
    for r in B.baca("migrasi_provinsi"):
        if r["kode_wilayah"] != "9999": MG[(r["tahun"], r["rincian"])] += float(r["nilai"])
    MR = defaultdict(float)
    for r in B.baca("migrasi_risen_provinsi"):
        if r["kode_wilayah"] != "9999": MR[(r["tahun"], r["rincian"])] += float(r["nilai"])
    print("  migrasi seumur hidup, jumlah masuk vs keluar antar provinsi (harus sama jika semua provinsi ada):", {t: (round(MG[(t, 'Migrasi Masuk')]), round(MG[(t, 'Migrasi Keluar')])) for t in sorted({k[0] for k in MG})})
    print("  migrasi risen, jumlah masuk vs keluar:", {t: (round(MR[(t, 'Migrasi risen masuk')]), round(MR[(t, 'Migrasi risen keluar')])) for t in sorted({k[0] for k in MR})})
    print("== 8. luas wilayah")
    L = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("luas_wilayah") if r["rincian"] == "Luas daerah"}
    for th in sorted({k[1] for k in L}):
        s = sum(v for (k, t), v in L.items() if t == th and k != "9999")
        print(f"  {th}: {sum(1 for (k,t) in L if t==th and k!='9999')} provinsi, jumlah {s:,.2f} km2 vs Indonesia {L.get(('9999', th), float('nan')):,.2f}")
    print("  luas kab/kota: tidak diambil (tidak seragam di domain provinsi); perbandingan jumlah kab/kota vs provinsi tidak bisa dilakukan")

    print("== 9. rentang indikator")
    def rng(kode, var, lo, hi, ri=None):
        v = [float(r["nilai"]) for r in B.baca(kode) if r["var_id"] == var and (ri is None or r["rincian"] == ri)]
        out = [x for x in v if not lo <= x <= hi]
        print(f"  {kode} {var}: n={len(v)} min {min(v)} maks {max(v)}; di luar [{lo},{hi}]: {len(out)}")
    for kode, var, lo, hi in (("tfr_provinsi", "1399", 1, 6), ("tfr_provinsi", "2801", 1, 6), ("tfr_provinsi", "s2210", 1, 8), ("tfr_kabkota", "2802", 0.5, 6), ("tfr_kabkota", "s2211", 1, 6),
                              ("cbr_cdr_provinsi", "s2212", 5, 45), ("cbr_kabkota", "s2213", 5, 45)):
        rng(kode, var, lo, hi)
    cdr = [float(r["nilai"]) for r in B.baca("cbr_cdr_provinsi") if r["var_id"] == "2809"]; cbr = [float(r["nilai"]) for r in B.baca("cbr_cdr_provinsi") if r["var_id"] == "2808"]
    print(f"  CDR 2809: {min(cdr)}-{max(cdr)} (n={len(cdr)}); CBR 2808: {min(cbr)}-{max(cbr)} (n={len(cbr)})")
    for kode, var in (("asfr_provinsi", "2803"), ("asfr_provinsi", "s2214"), ("asfr_kabkota", "s2215")):
        v = [float(r["nilai"]) for r in B.baca(kode) if r["var_id"] == var]; print(f"  ASFR {kode} {var}: {min(v)}-{max(v)} (n={len(v)})")
    pk = [float(r["nilai"]) for r in B.baca("perkotaan_provinsi")]; print(f"  % perkotaan: {min(pk)}-{max(pk)}")
    print("== 10. silang TFR dan CBR antar tabel (Long Form SP2020)")
    a = {r["kode_wilayah"]: float(r["nilai"]) for r in B.baca("tfr_provinsi") if r["var_id"] == "s2210" and r["tahun"] == "2020"}
    b = {r["kode_wilayah"]: float(r["nilai"]) for r in B.baca("tfr_kabkota") if r["var_id"] == "s2211" and r["tingkat"] == "provinsi"}
    dd = sorted((abs(a[k] - b[k]), k) for k in a if k in b); print(f"  TFR provinsi 2210 vs baris provinsi 2211: {len(dd)} pasangan, selisih mutlak maks {dd[-1] if dd else None}")
    a = {r["kode_wilayah"]: float(r["nilai"]) for r in B.baca("cbr_cdr_provinsi") if r["var_id"] == "s2212" and r["tahun"] == "2020"}
    b = {r["kode_wilayah"]: float(r["nilai"]) for r in B.baca("cbr_kabkota") if r["tingkat"] == "provinsi"}
    dd = sorted((abs(a[k] - b[k]), k) for k in a if k in b); print(f"  CBR provinsi 2212 vs baris provinsi 2213: {len(dd)} pasangan, selisih mutlak maks {dd[-1] if dd else None}")
    for kode in ("tfr_kabkota", "cbr_kabkota", "asfr_kabkota"):
        R = B.baca(kode)
        for var in sorted({r["var_id"] for r in R}):
            ws = {r["kode_wilayah"] for r in R if r["var_id"] == var and r["tingkat"] == "kabkota"}
            print(f"  {kode} {var}: {len(ws)} kab/kota")
    print(f"total {tot} baris")


if __name__ == "__main__":
    {"ambil": ambil, "cek": cek}[sys.argv[1]]()
