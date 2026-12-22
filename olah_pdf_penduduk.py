"""Penduduk kab/kota 2010-2020 (proyeksi basis SP2010) dari PDF publikasi BPS provinsi.

  python3 olah_pdf_penduduk.py parse   # kirim halaman tabel ke LlamaParse -> data/raw/publikasi_penduduk/_parse/*.md
  python3 olah_pdf_penduduk.py csv     # markdown -> data/penduduk_kabkota_proyeksi_sp2010.csv + cek

Kunci LlamaParse dibaca dari file di LLAMA_API_KEY_FILE (tidak pernah ditulis ke kode/data).
"""
import csv, os, re, sys, time, unicodedata

AKAR = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(AKAR, "data/raw/publikasi_penduduk")
MD = os.path.join(RAW, "_parse")
OUT = os.path.join(AKAR, "data/penduduk_kabkota_proyeksi_sp2010.csv")
SERI = "Proyeksi SP2010 (publikasi BPS provinsi)"

# prov: (pola file, halaman 1-based atau "semua", {nomor tabel: rincian}, desimal, pengali)
# desimal: "koma" = 1.234,5 ; "titik_ribuan" = 1.234 ; "koma_ribuan" = 1,234
SUMBER = {
    "12": ("12_*/*c4a18e.pdf", "18-20", {"1.1": "Jumlah", "1.2": "Laki-laki", "1.3": "Perempuan"}, "koma", 1000),
    "18": ("18_*/*646544.pdf", "semua", {"I.1.1": "Laki-laki", "I.1.2": "Perempuan", "I.1.3": "Jumlah"}, "titik_ribuan", 1),
    "36": ("36_*/*a723ef.pdf", "17-20", {"3.2": "Laki-laki", "3.3": "Perempuan", "3.4": "Jumlah"}, "koma_ribuan", 1),
    "53": ("53_*/*d7c140.pdf", "38-41", {"7.3": "Jumlah"}, "titik_ribuan", 100),
}
ALIAS = {"tts": "timor tengah selatan", "ttu": "timor tengah utara", "toba samosir": "toba samosir toba",
         "kota tangsel": "kota tangerang selatan", "tulangbawang barat": "tulang bawang barat",
         "tanjungbalai": "kota tanjung balai", "pematangsiantar": "kota pematang siantar"}


def pdf_dari(pola):
    import glob
    (f,) = glob.glob(os.path.join(RAW, pola))
    return f


def parse():
    import requests
    api = "https://api.cloud.llamaindex.ai/api/v1/parsing"
    kunci = open(os.environ["LLAMA_API_KEY_FILE"]).read().strip()
    h = {"Authorization": f"Bearer {kunci}"}
    os.makedirs(MD, exist_ok=True)
    for prov, (pola, hal, *_ ) in SUMBER.items():
        pdf = pdf_dari(pola)
        dst = os.path.join(MD, os.path.basename(pdf)[:-4] + ".md")
        if os.path.exists(dst):
            continue  # sudah dibayar, jangan parse ulang
        data = {"language": "id"}
        if hal != "semua":
            a, _, b = hal.partition("-")
            data["target_pages"] = ",".join(str(p - 1) for p in range(int(a), int(b or a) + 1))
        with open(pdf, "rb") as f:
            r = requests.post(f"{api}/upload", headers=h, files={"file": (os.path.basename(pdf), f, "application/pdf")}, data=data, timeout=300)
        r.raise_for_status()
        jid = r.json()["id"]
        for _ in range(240):
            s = requests.get(f"{api}/job/{jid}", headers=h, timeout=60).json().get("status")
            if s in ("SUCCESS", "ERROR", "CANCELED"):
                break
            time.sleep(5)
        if s != "SUCCESS":
            sys.exit(f"gagal {s} {pdf}")
        open(dst, "w").write(requests.get(f"{api}/job/{jid}/result/markdown", headers=h, timeout=120).json()["markdown"])
        print("ok", prov, dst)


def angka(s, gaya):
    s = s.replace("*", "").strip()
    if gaya == "koma":
        s = s.replace(".", "").replace(",", ".")
    elif gaya == "titik_ribuan":
        s = s.replace(".", "")
    else:
        s = s.replace(",", "")
    return float(s)


def norm(s):
    s = unicodedata.normalize("NFKD", s).lower().replace("kab.", "").replace("kabupaten", "")
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def referensi():
    ref = {}
    with open(os.path.join(AKAR, "data/penduduk_kabkota.csv")) as f:
        for r in csv.DictReader(f):
            ref.setdefault(r["kode_wilayah"][:2], {})[r["kode_wilayah"]] = r["wilayah"]
    return ref


def kode_untuk(nama, kab, prov):
    n = ALIAS.get(norm(nama), norm(nama))
    if n in ("jumlah", "provinsi banten", "ntt", "lampung") or n == norm(kab[prov + "00"]) or n == "sumatera utara":
        return prov + "00"
    cocok = [k for k, v in kab.items() if norm(v) == n]
    if not cocok and not n.startswith("kota "):
        cocok = [k for k, v in kab.items() if norm(v) == n and k[2:4] < "71"]
    if len(cocok) != 1:
        cocok = [k for k, v in kab.items() if norm(v) == n or norm(v) == "kota " + n]
    if len(cocok) != 1:
        sys.exit(f"nama tak cocok: {prov} {nama!r} -> {cocok}")
    return cocok[0]


def baca_md(prov):
    pola, _, peta, gaya, kali = SUMBER[prov]
    teks = open(os.path.join(MD, os.path.basename(pdf_dari(pola))[:-4] + ".md")).read()
    hasil, rinc = {}, None
    for baris in teks.splitlines():
        m = re.match(r"#+ .*?(?:Tabel\.?\s*)?\b(I\.\d\.\d|\d\.\d)\b", baris.replace("*", ""))
        if baris.startswith("#") and m:
            rinc = peta.get(m.group(1))  # judul "Lanjutan Tabel x" tetap memakai nomor yang sama
            continue
        if baris.startswith("#") and re.search(r"(?i)tabel|^#+ \*?\*?\d\.\d", baris):
            rinc = None
        if rinc is None or not baris.startswith("|"):
            continue
        sel = [c.strip() for c in baris.strip().strip("|").split("|")]
        if any("<br/>" in c for c in sel):
            tahun = [int(re.search(r"(20\d\d)", c).group(1)) if re.search(r"20\d\d", c) else None for c in sel]
            continue
        if all(set(c) <= set("-: ") or re.fullmatch(r"\(\d+\)", c) for c in sel) or not re.search(r"\d", "".join(sel[1:])):
            continue
        if gaya == "titik_ribuan" and any(re.search(r",\d+$", c) for c in sel[1:]):
            rinc = None  # tabel rasio tanpa judul (mis. rasio jenis kelamin Lampung) menyambung tabel penduduk
            continue
        nama_i = 1 if re.fullmatch(r"\d*", sel[0]) and len(sel) > 2 and not re.search(r"\d", sel[1]) else 0
        nama = sel[nama_i].replace("*", "")
        if norm(nama) in ("", "kota", "kab kota"):
            continue  # baris judul kolom yang terbaca sebagai isi
        for t, c in zip(tahun[nama_i + 1:], sel[nama_i + 1:]):
            if t and c.strip("* "):
                hasil[(nama, rinc, t)] = round(angka(c, gaya) * kali)
    return hasil


def buat_csv():
    ref, baris = referensi(), []
    for prov in SUMBER:
        kab = ref[prov]
        for (nama, rinc, t), v in sorted(baca_md(prov).items()):
            k = kode_untuk(nama, kab, prov)
            baris.append([k, kab[k], "provinsi" if k.endswith("00") else "kabkota", rinc, t, "Tahun", v, SERI + (" - versi BPS NTT (total beda dari proyeksi pusat)" if prov == "53" else ""), "pdf:" + os.path.basename(pdf_dari(SUMBER[prov][0]))])
    baris.sort(key=lambda r: (r[0], r[3], r[4]))
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("kode_wilayah,wilayah,tingkat,rincian,tahun,periode,nilai,seri,var_id".split(","))
        w.writerows(baris)
    print(len(baris), "baris ->", OUT)
    cek(baris)


def cek(baris):
    v = {(r[0], r[3], r[4]): r[6] for r in baris}
    gagal = 0
    for prov, (_, _, peta, _, kali) in SUMBER.items():
        tol = 0.002 if kali > 1 else 0.0005  # tabel dalam ribuan/ratusan: selisih pembulatan
        kodes = {k for k, _, _ in v if k[:2] == prov and not k.endswith("00")}
        for t in range(2010, 2021):
            for rinc in set(peta.values()):
                tot = v.get((prov + "00", rinc, t))
                anak = [v.get((k, rinc, t)) for k in kodes]
                if tot is None or None in anak:
                    print("HILANG", prov, rinc, t, tot is None, anak.count(None)); gagal += 1; continue
                if abs(sum(anak) - tot) > tol * tot:
                    print("JUMLAH≠", prov, rinc, t, sum(anak), tot); gagal += 1
            for k in kodes | {prov + "00"}:
                if (k, "Laki-laki", t) in v and abs(v[(k, "Laki-laki", t)] + v[(k, "Perempuan", t)] - v[(k, "Jumlah", t)]) > max(2 * kali, 2):
                    print("L+P≠", k, t); gagal += 1
        print(prov, len(kodes), "kab/kota")
    print("gagal", gagal)
    sys.exit(1 if gagal else 0)


if __name__ == "__main__":
    {"parse": parse, "csv": buat_csv}[sys.argv[1]]()
