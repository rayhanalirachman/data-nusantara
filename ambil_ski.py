"""Ambil status gizi balita per kab/kota dari buku SKI 2023 Dalam Angka (Kemenkes), Bab 15.

python3 -I ambil_ski.py   (butuh pymupdf) -> data/status_gizi_ski2023.csv
Buku: data/raw/ski_2023_dalam_angka.pdf, dari tautan di https://www.badankebijakan.kemkes.go.id/ski-2023-dalam-angka/
Kode wilayah dicocokkan lewat nama dengan data/pou_kabkota.csv dan pou_provinsi.csv.
"""
import csv, os, re
import pymupdf

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
HALAMAN = range(947, 965)
UKURAN = ["Stunting", "Wasting", "Underweight", "Overweight"]
ANGKA = r"\d+(?:[.,]\d+)?"
SEL = rf"(N/A\*?|{ANGKA}\s?\*{{0,3}})\s+(N/A\*?|{ANGKA}\s*[-–]\s*{ANGKA}\s*\*{{0,3}})"
BARIS = re.compile(r"^\s*(\D+?)\s+" + r"\s+".join([SEL] * 4) + r"(?:\s+(N/A\*?|[\d.]+\s?\*{0,3}))?\s*$")
# Ejaan buku -> ejaan BPS, diisi hanya untuk nama yang tidak cocok apa adanya.
EJAAN = {"toba": "tobasamosir", "kotapadangsidampuan": "kotapadangsidimpuan", "malangkepanjen": "malang", "mahakamhulu": "mahakamulu",
         "bangkabelitung": "kepbangkabelitung", "bolangmongondow": "bolaangmongondow", "bolaangmangondowutara": "bolaangmongondowutara", "kotamobagu": "kotakotamobagu",
         "sangihetalaud": "kepsangihe",                             # Talaud punya baris sendiri; ini kabupaten induknya
         "selayar": "kepselayar", "pangkajenekepulauan": "pangkajenedankepulauan", "pasangkayu": "mamujuutara",
         "keptanimbar": "malukutenggarabarat"}
BAB14 = {912: "Underweight", 914: "Stunting", 916: "Wasting"}        # tabel provinsi; total = kolom parah + kolom sedang


def rapi(nama):
    n = re.sub(r"[^a-z]", "", nama.lower().replace("kabupaten ", ""))
    return re.sub(r"^kepulauan", "kep", n)


def angka(t):
    return float(t.replace(",", "."))


def main():
    prov, kab = {}, {}
    for r in csv.DictReader(open(os.path.join(DATA, "pou_provinsi.csv"), encoding="utf-8")):
        if r["tingkat"] == "provinsi":
            prov[rapi(r["wilayah"])] = (r["kode_wilayah"], r["wilayah"])
    for r in csv.DictReader(open(os.path.join(DATA, "pou_kabkota.csv"), encoding="utf-8")):
        kab[r["kode_wilayah"][:2], rapi(r["wilayah"])] = (r["kode_wilayah"], r["wilayah"])

    tabel, no, bab14 = {}, None, {}
    for p, hal in enumerate(pymupdf.open(os.path.join(DATA, "raw", "ski_2023_dalam_angka.pdf")), 1):
        if p in BAB14:
            for b in hal.get_text(sort=True).split("\n"):
                m = re.match(r"^\s*(\D+?)\s+(\d.*)$", b)
                a = re.findall(rf"({ANGKA})\*{{0,3}}\s+({ANGKA})\s*[-–]\s*({ANGKA})", m[2]) if m else []
                if len(a) in (3, 4):
                    n = EJAAN.get(rapi(m[1]), rapi(m[1]))
                    bab14[n, BAB14[p]] = round(angka(a[0][0]) + angka(a[1][0]), 1), "", ""
                    if len(a) == 4:
                        bab14[n, "Overweight"] = tuple(map(angka, a[3]))
        if p not in HALAMAN:
            continue
        for b in hal.get_text(sort=True).split("\n"):
            m = re.search(r"Tabel 15\.\s*(\d+)", b)
            if m:
                no = int(m[1])
            m = BARIS.match(b)
            if m:
                tabel.setdefault(no, []).append((p, m.groups()))
    assert sorted(tabel) == list(range(1, 39)), sorted(tabel)

    hasil, gagal = [], []
    for no, isi in tabel.items():
        nama_prov = isi[-1][1][0]                                    # baris terakhir tiap tabel = total provinsi
        kp = prov.get(EJAAN.get(rapi(nama_prov), rapi(nama_prov)))
        if not kp:
            gagal.append((no, "PROVINSI", nama_prov)); continue
        for i, (p, g) in enumerate(isi):
            n = rapi(g[0])
            w = kp if i == len(isi) - 1 else kab.get((kp[0][:2], EJAAN.get(n, n)))
            if not w:
                gagal.append((no, nama_prov, g[0])); continue
            for u, (v, ci) in zip(UKURAN, zip(g[1:9:2], g[2:9:2])):
                if v.startswith("N/A"):
                    hasil.append([*w, w is kp, u, "", "", "", "tidak ditampilkan: response rate < 70%", p]); continue
                a, z = re.findall(ANGKA, ci)
                hasil.append([*w, w is kp, u, angka(v.rstrip("* ")), angka(a), angka(z), "RSE > 25%" if "**" in v + ci else "", p])
    assert not gagal, gagal
    # total provinsi di Bab 15 harus sama dengan tabel provinsi di Bab 14 (selisih 0,1 = pembulatan dua kolom)
    beda = [(h[1], h[3], h[4], bab14[rapi(h[1]), h[3]][0]) for h in hasil if h[2] and abs(h[4] - bab14[rapi(h[1]), h[3]][0]) > 0.15]
    print("beda dengan Bab 14:", beda or "tidak ada")
    assert len({(h[0], h[3]) for h in hasil}) == len(hasil) == (514 + 38) * 4, len(hasil)
    hasil += [["9999", "INDONESIA", None, u, *bab14["indonesia", u], "", next((p for p in BAB14 if BAB14[p] == u), 916)] for u in UKURAN]
    for h in hasil:
        assert h[4] == "" or h[5] == "" or 0 <= h[5] <= h[4] <= h[6] <= 100, h
    with open(os.path.join(DATA, "status_gizi_ski2023.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow("kode_wilayah wilayah tingkat rincian tahun periode nilai seri var_id batas_bawah batas_atas mutu halaman_pdf".split())
        for k, n, p, u, v, a, z, m, hal in sorted(hasil, key=lambda h: (h[0], h[3])):
            w.writerow([k, n, "nasional" if p is None else "provinsi" if p else "kabkota", u, 2023, "Tahun", v, "SKI 2023", "SKI 2023 Bab 15", a, z, m, hal])
    print(len(hasil), "baris; kosong", sum(h[4] == "" for h in hasil), "; RSE > 25%", sum(h[7].startswith("RSE") for h in hasil))


if __name__ == "__main__":
    main()
