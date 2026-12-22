#!/usr/bin/env python3
"""Ubah batas kab/kota BIG jadi peta ringkas untuk situs (data/geo/peta_web.json).

Pakai: python3 ambil_geo.py
Masukan: data/raw/geo/big_kabkota_2026_06.geojson (asal dan syarat pakainya di data/geo/README.md).
Hasil: kab = {kode BPS: jalur SVG}, batas = garis batas antarprovinsi. Garis yang dipakai dua wilayah
disederhanakan sekali saja, jadi tidak ada celah atau tumpang tindih di antara keduanya.
"""
import json, os, re
from collections import defaultdict
import duckdb

HERE = os.path.dirname(os.path.abspath(__file__))
SKALA, KIRI, ATAS = 500.0, 93.0, 7.0  # satuan peta per derajat, bujur kiri, lintang atas
HALUS = 6.0  # simpangan garis terbesar (satuan peta; 1 satuan = sekitar 220 m); wilayah kecil lebih teliti
PULAU = 60.0  # pulau yang lebih kecil dari ini (satuan persegi) tidak digambar, kecuali yang terbesar di wilayahnya
ALIAS = {"kepulauanbangkabelitung": "kepbangkabelitung", "daerahistimewayogyakarta": "diyogyakarta", "daerahkhususibukotajakarta": "dkijakarta", "daerahkhususjakarta": "dkijakarta",
         "kotapadangsidempuan": "kotapadangsidimpuan", "mahakamhulu": "mahakamulu", "kepsiautagulandangbiaro": "siautagulandangbiaro"}


def norm(s):
    s = re.sub(r"[^a-z]|administrasi", "", re.sub(r"^(kabupaten|kab\.?)\s+", "", s.lower().strip()))
    return ALIAS.get(s, s)


def sederhana(g, halus):
    """Douglas-Peucker: titik ujung selalu tetap."""
    simpan, tumpuk = {0, len(g) - 1}, [(0, len(g) - 1)]
    while tumpuk:
        a, b = tumpuk.pop()
        (x, y), (u, v) = g[a], g[b]
        dx, dy = u - x, v - y
        l2 = dx * dx + dy * dy
        jauh, m = halus * halus, None
        for i in range(a + 1, b):
            px, py = g[i][0] - x, g[i][1] - y
            t = min(1, max(0, (px * dx + py * dy) / l2)) if l2 else 0
            d = (px - t * dx) ** 2 + (py - t * dy) ** 2
            if d > jauh:
                jauh, m = d, i
        if m:
            simpan.add(m)
            tumpuk += [(a, m), (m, b)]
    return [g[i] for i in sorted(simpan)]


def luas(r):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))) / 2


def jalur(r, tutup):
    r = [p for i, p in enumerate(r) if not i or p != r[i - 1]]
    if tutup and r[0] == r[-1]:
        r = r[:-1]
    d = "".join(f"{' ' if n and a >= 0 else ''}{a}" + f"{' ' if b >= 0 else ''}{b}" for n, (a, b) in enumerate((q[0] - p[0], q[1] - p[1]) for p, q in zip(r, r[1:])))
    return f"M{r[0][0]} {r[0][1]}l{d}{'z' if tutup else ''}"


def main():
    db = duckdb.connect(os.path.join(HERE, "data", "database.duckdb"), read_only=True)
    wil = db.execute("SELECT kode, nama, tingkat FROM wilayah").fetchall()
    prov = {norm(n): k[:2] for k, n, t in wil if t == "provinsi"}
    kode = {(k[:2], norm(n)): k for k, n, t in wil if t == "kabkota"}
    cincin = defaultdict(list)  # kode -> cincin, titik penutup dibuang
    for f in json.load(open(os.path.join(HERE, "data", "raw", "geo", "big_kabkota_2026_06.geojson"), encoding="utf-8"))["features"]:
        p, c = f["properties"], f["geometry"]["coordinates"]
        k = kode[(prov[norm(p["WADMPR"])], norm(p["WADMKK"]))]
        assert k not in cincin, k
        for poli in c if f["geometry"]["type"] == "MultiPolygon" else [c]:
            for r in poli:
                cincin[k].append([((x - KIRI) * SKALA, (ATAS - y) * SKALA) for x, y in r[:-1]])
    assert set(cincin) == set(kode.values()) and len(cincin) == 514

    pemilik = defaultdict(set)  # ruas garis -> wilayah yang memakainya
    for k, rs in cincin.items():
        for r in rs:
            for a, b in zip(r, r[1:] + r[:1]):
                pemilik[(min(a, b), max(a, b))].add(k)
    sisi = lambda a, b: pemilik[(min(a, b), max(a, b))]
    cabang = defaultdict(set)
    for a, b in pemilik:
        cabang[a].add(b), cabang[b].add(a)

    teliti = {k: .03 * max(map(luas, rs)) ** .5 for k, rs in cincin.items()}
    jadi, batas = {}, []
    def busur(g):
        kunci = min((g[0], g[1], g[-1]), (g[-1], g[-2], g[0]))
        balik = kunci != (g[0], g[1], g[-1])
        if kunci not in jadi:
            h = [(round(x), round(y)) for x, y in sederhana(g[::-1] if balik else g, min(HALUS, *(teliti[k] for k in sisi(g[0], g[1]))))]
            jadi[kunci] = h
            if len({k[:2] for k in sisi(g[0], g[1])}) > 1:
                batas.append(h)
        return jadi[kunci][::-1] if balik else jadi[kunci]

    kab = {}
    for k, rs in cincin.items():
        bentuk = []
        for r in rs:
            n = len(r)
            # simpul: titik tempat garisnya bercabang atau pemiliknya berganti
            simpul = [i for i in range(n) if len(cabang[r[i]]) != 2 or sisi(r[i - 1], r[i]) != sisi(r[i], r[(i + 1) % n])]
            if len(simpul) < 2:  # pulau: dibelah di titik terkecil dan titik terjauh darinya, sama untuk kedua pemiliknya
                a = simpul[0] if simpul else r.index(min(r))
                simpul = sorted({a, max(range(n), key=lambda i: ((r[i][0] - r[a][0]) ** 2 + (r[i][1] - r[a][1]) ** 2, r[i]))})
            utuh = []
            for a, b in zip(simpul, simpul[1:] + [simpul[0] + n]):
                utuh += busur([r[i % n] for i in range(a, b + 1)])[:-1]
            bentuk.append((luas(r), utuh))
        besar = max(b[0] for b in bentuk)
        pakai = [u for l, u in bentuk if l >= min(PULAU, besar * .05) and len(set(u)) > 2]
        if not pakai:  # wilayah sangat kecil: tetap digambar apa adanya
            pakai = [[(round(x), round(y)) for x, y in max(rs, key=luas)]]
        kab[k] = "".join(jalur(u, True) for u in pakai)
    assert len(kab) == 514 and all(d.count("z") for d in kab.values())
    keluar = os.path.join(HERE, "data", "geo", "peta_web.json")
    json.dump({"kab": dict(sorted(kab.items())), "batas": "".join(jalur(b, False) for b in batas if len(set(b)) > 1)}, open(keluar, "w"), separators=(",", ":"))
    print(f"cek OK: 514 kab/kota, semua kode cocok; {os.path.getsize(keluar) // 1000} KB")


if __name__ == "__main__":
    main()
