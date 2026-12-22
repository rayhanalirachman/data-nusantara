#!/usr/bin/env python3
"""PDRB kab/kota tahunan 2010-2025 (menurut pengeluaran, termasuk total PDRB) dan PDB nasional menurut pengeluaran dari BPS WebAPI.
Memakai ambil_bps.py. Hanya MENAMBAH berkas baru dan baris katalog; berkas lain, diagnostik.json tidak disentuh.
  BPS_API_KEY_FILE=/path/key python3 ambil_bps_pdrb.py ambil
  python3 ambil_bps_pdrb.py cek"""
import csv, json, os, sys
from collections import defaultdict
from datetime import date
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ambil_bps as B

D = []
def add(kode, var, nama, seri, **kw): D.append(dict(kode=kode, var=var, nama=nama, seri=seri, **kw))
P = ("Tahunan 2010-2025, 514 kab/kota (kode wilayah 4 digit); rincian = 6 komponen pengeluaran + 'PDRB' (total PDRB kab/kota). "
     "Tidak ada rincian 17 lapangan usaha. Kode Papua: lihat catatan_pdrb.md.")
add("pdrb_kabkota_tahunan_adhb", 2193, "PDRB tahunan harga berlaku menurut pengeluaran, kab/kota (2010-2025)", "Seri 2010 ADHB tahunan menurut pengeluaran (tabel 2193)", catatan=P)
add("pdrb_kabkota_tahunan_adhk", 2194, "PDRB tahunan harga konstan 2010 menurut pengeluaran, kab/kota (2010-2025)", "Seri 2010 ADHK tahunan menurut pengeluaran (tabel 2194)", catatan=P)
PN = "Nasional, rincian = komponen pengeluaran (32 baris termasuk sub-komponen), triwulanan + Tahunan. Harga berlaku/konstan dibedakan oleh var_id dan seri (bukan kolom rincian)."
add("pdb_pengeluaran_nasional", 1955, "PDB triwulanan harga berlaku menurut pengeluaran, nasional", "Seri 2010 ADHB menurut pengeluaran (tabel 1955)", wil="nasional", induk=True, catatan=PN)
add("pdb_pengeluaran_nasional", 1956, "PDB triwulanan harga konstan 2010 menurut pengeluaran, nasional", "Seri 2010 ADHK menurut pengeluaran (tabel 1956)", wil="nasional", induk=True, catatan=PN)
def _decode(cfg, d, diag, _asli=B.decode):
    """Label sub-komponen (a. Barang, b. Jasa, a.1. ...) berulang di bawah Ekspor dan Impor: beri awalan induk (val//100*100)."""
    if not cfg.get("induk"): return _asli(cfg, d, diag)
    lab = {v["val"]: B.clean(v["label"]) for v in d["vervar"]}
    var = cfg["var"]; out = []; dc = d["datacontent"]
    B_ = _asli(cfg, d, diag)  # hanya untuk menghitung diag (cocok/isi)
    for v in d["vervar"]:
        ind = lab.get(v["val"] // 100 * 100) if v["val"] % 100 else None
        nm = B.clean(v["label"]); rc = f"{ind} | {nm}" if ind and nm[:1].islower() else nm  # Diskrepansi Statistik bukan anak Impor
        for t in d["turvar"]:
            for y in d["tahun"]:
                for pr in d["turtahun"]:
                    k = f"{v['val']}{var}{t['val']}{y['val']}{pr['val']}"
                    n = B.angka(dc[k]) if k in dc else None
                    if n is not None: out.append(["9999", "Indonesia", "nasional", rc, int(B.clean(y["label"])), B.clean(pr["label"]), n, cfg["seri"], var])
    return out
B.decode = _decode
KODES = list(dict.fromkeys(c["kode"] for c in D))
KP = os.path.join(B.DATA, "katalog.csv")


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
        if rows_k:
            rows_k.sort(key=lambda r: (r[8], r[7], r[0], r[3], r[4], r[5]))
            with open(os.path.join(B.DATA, f"{kode}.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f); w.writerow(B.COLS); w.writerows(rows_k)
            baru += kat_k
    if baru:
        with open(KP, "a", newline="", encoding="utf-8") as f: csv.writer(f).writerows(baru)  # hanya menambah
    if B.GAGAL: print("Permintaan gagal:", [g[0] for g in B.GAGAL])


def cek():
    tot = 0
    print("== 1. duplikat dan numerik")
    for kode in KODES:
        R = B.baca(kode); tot += len(R)
        ks = [(r["kode_wilayah"], r["rincian"], r["tahun"], r["periode"], r["seri"], r["var_id"]) for r in R]
        assert len(ks) == len(set(ks)), f"duplikat di {kode}"
        for r in R: float(r["nilai"])
        print(f"OK {kode}: {len(R)} baris")
    TOT = "Produk Domestik Regional Bruto"
    for jenis, kode, kp, ko, hn in (("ADHB", "pdrb_kabkota_tahunan_adhb", "pdrb_prov_adhb", "pdrb_kabkota_adhb", "Harga Berlaku"),
                                    ("ADHK", "pdrb_kabkota_tahunan_adhk", "pdrb_prov_adhk", "pdrb_kabkota_adhk", "Harga Konstan 2010")):
        K = [r for r in B.baca(kode)]
        print(f"== 2{jenis}. jumlah wilayah per tahun:", " ".join(f"{y}:{n}" for y, n in sorted(
            {y: len({r['kode_wilayah'] for r in K if r['tahun'] == y and r['rincian'] == 'PDRB'}) for y in {r['tahun'] for r in K}}.items())))
        print(f"== 3{jenis}. jumlah kab/kota vs total provinsi (Tahunan)")
        P = {(r["kode_wilayah"], int(r["tahun"])): float(r["nilai"]) for r in B.baca(kp) if r["periode"] == "Tahunan" and r["rincian"] == TOT}
        S = defaultdict(float); n = defaultdict(int)
        for r in K:
            if r["rincian"] == "PDRB" and r["tingkat"] == "kabkota":
                pf = r["kode_wilayah"][:2]; th = int(r["tahun"])
                if th < 2024: pf = {"92": "91", "95": "94", "96": "94", "97": "94"}.get(pf, pf)  # file provinsi: 38 provinsi baru mulai 2024
                k = (pf, th); S[k] += float(r["nilai"]); n[k] += 1
        g = sorted(((S[k] - P[k]) / P[k], k, n[k]) for k in S if k in P)
        tanpa = sorted(k for k in S if k not in P)
        print(f"  {len(g)} provinsi-tahun; selisih relatif min {g[0][0]:.4f} {g[0][1:]}, median {g[len(g)//2][0]:.4f}, maks {g[-1][0]:.4f} {g[-1][1:]}; tanpa pasangan provinsi: {len(tanpa)} {tanpa[:8]}")
        print("  |selisih| > 5%:", [(round(x[0], 3), x[1], x[2]) for x in g if abs(x[0]) > 0.05][:15])
        for y in (2010, 2015, 2021, 2025):
            s = sum(v for (p, t), v in S.items() if t == y); sp = sum(v for (p, t), v in P.items() if t == y and p in {k[0] for k in S if k[1] == y})
            print(f"  {y}: jumlah semua kab/kota {s:,.0f} vs jumlah provinsi {sp:,.0f}, selisih {100*(s-sp)/sp:.2f}%")
        print(f"== 4{jenis}. tumpang tindih 2022-2025 dengan {ko} (var 2533/2534, rincian PDRB, Tahunan dan triwulan)")
        O = {(r["kode_wilayah"], r["tahun"], r["periode"]): float(r["nilai"]) for r in B.baca(ko) if r["var_id"] in ("2533", "2534") and r["rincian"] == "PDRB"}
        sm = {(r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in K if r["rincian"] == "PDRB"}
        cmp_ = [(abs(sm[(k[0], k[1])] - v), k) for k, v in O.items() if k[2] == "Tahunan" and (k[0], k[1]) in sm]
        miss = [k for k, v in O.items() if k[2] == "Tahunan" and (k[0], k[1]) not in sm]
        cmp_.sort(reverse=True)
        print(f"  {len(cmp_)} pasangan Tahunan; selisih mutlak maks {cmp_[0][0]:.4f} {cmp_[0][1]}; > 0.01: {sum(1 for x in cmp_ if x[0] > 0.01)}; ada di lama tak ada di baru: {len(miss)} {miss[:6]}")
        print("  selisih > 0.01:", [(x[1], round(x[0], 2)) for x in cmp_ if x[0] > 0.01])
        assert sum(1 for x in cmp_ if x[0] > 0.01) <= 3 and max(x[0] / O[x[1]] for x in cmp_) < 0.005 and not miss, "tumpang tindih tidak cocok"
    print("== 5. ADHK 2010 = ADHB 2010")
    a = {(r["kode_wilayah"], r["rincian"]): float(r["nilai"]) for r in B.baca("pdrb_kabkota_tahunan_adhb") if r["tahun"] == "2010"}
    b = {(r["kode_wilayah"], r["rincian"]): float(r["nilai"]) for r in B.baca("pdrb_kabkota_tahunan_adhk") if r["tahun"] == "2010"}
    d = sorted((abs(a[k] - b[k]), k) for k in a if k in b); dp = [x for x in d if x[1][1] == "PDRB"]
    print(f"  kab/kota: {len(d)} pasangan, selisih mutlak maks {d[-1][0]:.4f} {d[-1][1]}; {sum(1 for x in d if x[0] > 0.01)} > 0.01 (komponen; total PDRB: maks {dp[-1][0]:.4f}); hanya di salah satu: {len(set(a) ^ set(b))}")
    assert dp[-1][0] < 0.011 and not set(a) ^ set(b)
    N = defaultdict(dict)
    for r in B.baca("pdb_pengeluaran_nasional"): N[(r["var_id"], r["tahun"], r["periode"])][r["rincian"]] = float(r["nilai"])
    dn = [(abs(N[("1955", "2010", p)][k] - N[("1956", "2010", p)][k]), p, k) for p in ("Tahunan",) for k in N[("1955", "2010", p)] if k in N[("1956", "2010", p)]]
    dn.sort(reverse=True); print(f"  nasional pengeluaran 2010 Tahunan: {len(dn)} pasangan, selisih mutlak maks {dn[0]} (triwulan 2010 ADHK != ADHB, wajar: tahun dasar = rata-rata/total tahunan)")
    assert dn[0][0] < 0.01
    print("== 6. PDB pengeluaran nasional (total) vs PDB lapangan usaha (pdb_nasional_lu)")
    tl = [k for k in N[("1955", "2024", "Tahunan")]]; print("  rincian:", [k[:40] for k in tl])
    tk = next(k for k in tl if "PRODUK DOMESTIK BRUTO" in k.upper() or "PDB" in k.upper())
    L = {}
    for r in B.baca("pdb_nasional_lu"):
        if r["rincian"].startswith("C. PRODUK DOMESTIK BRUTO"): L[(r["rincian"].split(" | ")[1], r["tahun"], r["periode"])] = float(r["nilai"])
    for var, hn in (("1955", "Harga Berlaku"), ("1956", "Harga Konstan 2010")):
        g = [(abs(v[tk] - L[(hn, y, p)]) / L[(hn, y, p)], y, p, v[tk], L[(hn, y, p)]) for (vv, y, p), v in N.items() if vv == var and tk in v and (hn, y, p) in L]
        g.sort(reverse=True)
        print(f"  {var} total '{tk[:30]}' vs LU: {len(g)} periode, selisih relatif maks {g[0][0]:.6f} {g[0][1:]}; > 1e-4: {sum(1 for x in g if x[0] > 1e-4)}")
        print("   periode tanpa pasangan di LU:", sorted((y, p) for (vv, y, p), v in N.items() if vv == var and (hn, y, p) not in L)[:8])
    print(f"total {tot} baris")


if __name__ == "__main__":
    {"ambil": ambil, "cek": cek}[sys.argv[1]]()
