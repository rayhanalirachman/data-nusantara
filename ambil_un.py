#!/usr/bin/env python3
"""Ambil data SDG nasional Indonesia (areaCode 360) dari UN SDG API.
Pakai:  python3 ambil_un.py        unduh + tulis data/sdg_nasional_un.csv
        python3 ambil_un.py cek    cek hitungan & kunci dari disk (tanpa jaringan)
Angka disimpan apa adanya dari sumber."""
import csv, glob, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
RAW = os.path.join(D, "raw", "un")
URL = "https://unstats.un.org/SDGAPI/v1/sdg/Indicator/Data?indicator=%s&areaCode=360&pageSize=1000&page=%d"
KOLOM = "indikator seri_kode seri rincian tahun nilai satuan sifat sumber catatan".split()
# atribut/field yang sudah punya kolom sendiri
SENDIRI = {"Nature", "Units"}
EXTRA = ["upperBound", "lowerBound", "basePeriod", "timeCoverage", "geoInfoUrl"]

def kode_semua():
    with open(os.path.join(D, "sdg_indikator_un.csv"), encoding="utf-8") as f:
        return [r["indikator"] for r in csv.DictReader(f)]

def get(kode, hal):
    for i in range(4):  # 1 percobaan + 3 ulangan
        try:
            req = urllib.request.Request(URL % (kode, hal), headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                b = r.read()
            json.loads(b)
            return b
        except Exception as e:
            err = e
            time.sleep(5 * (i + 1))
    sys.exit("GAGAL: indikator %s halaman %d: %s" % (kode, hal, err))

def unduh(kode):
    hal, total = 1, 1
    while hal <= total:
        b = get(kode, hal)
        open(os.path.join(RAW, "%s_%d.json" % (kode, hal)), "wb").write(b)
        total = json.loads(b)["totalPages"]
        hal += 1
    return kode

def baca(kode):
    """semua halaman satu indikator dari disk -> (totalElements, [baris data], jumlah halaman)"""
    fs = sorted(glob.glob(os.path.join(RAW, kode + "_*.json")), key=lambda p: int(p.rsplit("_", 1)[1][:-5]))
    rows, te = [], None
    for p in fs:
        d = json.load(open(p, encoding="utf-8"))
        te = d["totalElements"]
        rows += d["data"]
    return te, rows, len(fs)

def teks(x):
    return "" if x is None else str(x)

def baris(kode, o):
    tp = o["timePeriodStart"]
    cat = list(o.get("footnotes") or [])
    tahun = int(tp)
    if tp != tahun:
        cat.append("timePeriodStart=%s" % tp)
    td = o.get("time_detail")
    if td is not None and str(td) != str(tahun):
        cat.append("time_detail=%s" % td)
    for k in EXTRA:
        if o.get(k) is not None:
            cat.append("%s=%s" % (k, o[k]))
    at = o.get("attributes") or {}
    for k in sorted(at):
        if k not in SENDIRI:
            cat.append("%s=%s" % (k, at[k]))
    rin = ";".join("%s=%s" % (k, v) for k, v in sorted((o.get("dimensions") or {}).items()))
    return [kode, o["series"], o["seriesDescription"], rin, tahun, teks(o["value"]),
            teks(at.get("Units")), teks(at.get("Nature")), teks(o.get("source")), " | ".join(map(str, cat))]

def tulis():
    n = 0
    with open(os.path.join(D, "sdg_nasional_un.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(KOLOM)
        for k in kode_semua():
            for o in baca(k)[1]:
                w.writerow(baris(k, o)); n += 1
    return n

def cek():
    kode = kode_semua()
    ok = True
    total = 0
    for k in kode:
        te, rows, _ = baca(k)
        if te is None:
            print("TIDAK ADA RAW:", k); ok = False; continue
        total += len(rows)
        if te != len(rows):
            print("totalElements %s != baris %s untuk %s" % (te, len(rows), k)); ok = False
    with open(os.path.join(D, "sdg_nasional_un.csv"), encoding="utf-8", newline="") as f:
        csvrows = list(csv.DictReader(f))
    print("indikator %d, observasi raw %d, baris CSV %d" % (len(kode), total, len(csvrows)))
    if total != len(csvrows):
        ok = False; print("JUMLAH CSV != RAW")
    cnt = {}
    for r in csvrows:
        key = (r["indikator"], r["seri_kode"], r["rincian"], r["tahun"])
        cnt[key] = cnt.get(key, 0) + 1
    dup = {k: v for k, v in cnt.items() if v > 1}
    print("kunci unik: %d, kunci ganda: %d" % (len(cnt), len(dup)))
    for k, v in list(dup.items())[:10]:
        print("  ganda", v, k)
    print("OK" if ok else "ADA MASALAH")
    return ok

if __name__ == "__main__":
    if sys.argv[1:] == ["cek"]:
        sys.exit(0 if cek() else 1)
    os.makedirs(RAW, exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        for i, k in enumerate(ex.map(unduh, kode_semua()), 1):
            if i % 25 == 0: print("unduh", i, k, flush=True)
    print("baris ditulis:", tulis())
    cek()
