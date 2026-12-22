"""OCR grafik batang provinsi SSGI 2021 hal. 30-54 (label ada di dalam gambar) -> data/ssgi_2021_ocr.csv.

Dijalankan sekali (butuh macOS: swift + Vision; PIL): python3 -I baca_grafik_ssgi2021.py [halaman ...]
ambil_ssgi.py hanya membaca CSV hasilnya, jadi tidak perlu OCR saat membangun ulang.
Satu batang diterima hanya bila (a) angka OCR cocok dengan tinggi batang terhadap sumbu (toleransi 1% skala penuh sumbu)
dan (b) labelnya cocok dengan satu provinsi (tiap provinsi tepat sekali di halaman itu).
"""
import csv, difflib, math, os, re, statistics, subprocess, sys, tempfile
import pymupdf
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ambil_ssgi as A

SWIFT = r'''import Foundation
import Vision
import AppKit
// pakai: swift ocr.swift gambar1.png gambar2.png ... -> TSV: berkas, teks, keyakinan, x, y, lebar, tinggi (piksel, y dari atas)
for path in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
    let W = Double(cg.width), H = Double(cg.height)
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false
    req.minimumTextHeight = 0.005
    let h = VNImageRequestHandler(cgImage: cg, options: [:])
    try? h.perform([req])
    for o in (req.results ?? []) {
        guard let c = o.topCandidates(1).first else { continue }
        let b = o.boundingBox
        print("\(path)\t\(c.string)\t\(String(format: "%.3f", c.confidence))\t\(String(format: "%.1f", b.minX*W))\t\(String(format: "%.1f", (1-b.maxY)*H))\t\(String(format: "%.1f", b.width*W))\t\(String(format: "%.1f", b.height*H))")
    }
}
'''
Z = 4                                   # skala render
HALAMAN = list(range(30, 55))
KELUAR = os.path.join(A.DATA, "ssgi_2021_ocr.csv")
KOLOM = "halaman urut label_ocr kode_wilayah nama_wilayah nilai_ocr nilai_teks nilai_tinggi status alasan sumbu_maks".split()
BARU = {"papuaselatan", "papuatengah", "papuapegunungan", "papuabaratdaya"}   # 2021 masih 34 provinsi
KANDIDAT = {k: v for k, v in A.PROV.items() if k not in BARU}
KANDIDAT["indonesia"] = ("9999", "Indonesia")


def render(pg, x0, y0, x1, y1):
    pm = pg.get_pixmap(matrix=pymupdf.Matrix(Z, Z), clip=pymupdf.Rect(x0, y0, x1, y1))
    return Image.frombytes("RGB", (pm.width, pm.height), pm.samples)


def ocr(gambar):
    """daftar gambar PIL -> per gambar [(teks, yakin, x, y, w, h)] (piksel, y dari atas)"""
    with tempfile.TemporaryDirectory() as t:
        paths = []
        sw = os.path.join(t, "ocr_vision.swift"); open(sw, "w").write(SWIFT)
        for i, im in enumerate(gambar):
            p = os.path.join(t, f"{i}.png"); im.save(p); paths.append(p)
        out = subprocess.run(["swift", sw] + paths, capture_output=True, text=True, check=True).stdout
    hasil = [[] for _ in gambar]
    for ln in out.splitlines():
        f = ln.split("\t")
        if len(f) == 7:
            hasil[int(os.path.basename(f[0])[:-4])].append((f[1], float(f[2]), *map(float, f[3:])))
    return hasil


def warna_batang(px):
    r, g, b = px
    return (b > 150 and b - r > 60) or (r > 140 and g < 70 and b < 70)


def batang(im):
    """-> (daftar (pusat_x, atas_y, bawah_y) dalam piksel, lebar batang). Batang = deretan kolom berwarna batang."""
    W, H = im.size; px = im.load()
    atas = [None] * W; bawah = [None] * W
    for x in range(W):
        ys = [y for y in range(H) if warna_batang(px[x, y])]
        if len(ys) > 8:
            atas[x], bawah[x] = min(ys), max(ys)
    run, runs = [], []
    for x in range(W + 1):
        if x < W and atas[x] is not None:
            run.append(x)
        elif run:
            if len(run) > 0.4 * Z * 4: runs.append(run)
            run = []
    out = []
    for r in runs:
        mid = r[len(r) // 5: len(r) - len(r) // 5] or r
        out.append(((r[0] + r[-1]) / 2, statistics.median(atas[x] for x in mid), statistics.median(bawah[x] for x in mid), len(r)))
    return out


def angka(t):
    t = t.strip().replace(",", ".").replace(" ", "")
    return float(t) if re.fullmatch(r"\d{1,3}(\.\d{1,2})?", t) else None


def cocok_prov(teks):
    """label OCR -> (kunci KANDIDAT, alasan); cocok hanya bila jelas lebih baik dari yang kedua"""
    r = rapi_label(teks)
    if len(r) < 4:
        return None
    if r in KANDIDAT:
        return r
    sk = sorted(((difflib.SequenceMatcher(None, r, k).ratio(), k) for k in KANDIDAT), reverse=True)
    if sk[0][0] >= 0.8 and sk[0][0] - sk[1][0] >= 0.08:
        return sk[0][1]
    suf = [k for k in KANDIDAT if len(r) >= 7 and k.endswith(r)]   # label terpotong di tepi
    return suf[0] if len(suf) == 1 else None


def rapi_label(t):
    return A.rapi(re.sub(r"^[^A-Za-z]+", "", t))


def baca_halaman(pg, p):
    W, H = pg.rect.width, pg.rect.height
    full = render(pg, 0, 0, W, H)
    Y0 = 125 * Z                                                          # abaikan judul/logo di atas dan hiasan di bawah
    bs = [(x, a + Y0, b + Y0, n) for x, a, b, n in batang(full.crop((0, Y0, full.width, 450 * Z)))]
    if len(bs) != 35:
        return None, f"jumlah batang terdeteksi {len(bs)} (harus 35)"
    dasar = statistics.median(b[2] for b in bs); pitch = (bs[-1][0] - bs[0][0]) / 34
    # sumbu: OCR label angka di sisi kiri batang pertama
    ay0, ay1 = min(b[1] for b in bs) - 30 * Z, dasar + 12 * Z
    sumbu = render(pg, max(bs[0][0] - 3.4 * pitch, 0) / Z, max(ay0, 0) / Z, (bs[0][0] - 0.65 * pitch) / Z, ay1 / Z)   # sisi kiri batang pertama, di luar angka batang
    # nilai: di atas batang (teks vertikal) -> baca 0 derajat dan diputar 90 derajat
    vy0 = max(min(b[1] for b in bs) - 50 * Z, 0)
    # potongan sempit (9 batang, tumpang tindih) agar Vision tidak melewatkan angka; tiap potongan dibaca 0 dan 90 derajat
    pot = []
    for k in range(0, 35, 8):
        a, z = k, min(k + 9, 34)
        pot.append((int(bs[a][0] - 0.8 * pitch), full.crop((int(bs[a][0] - 0.8 * pitch), int(vy0), int(bs[z][0] + 0.8 * pitch), int(dasar)))))
    lab_c = full.crop((int(max(bs[0][0] - 12 * pitch, 0)), int(dasar + 2), int(min(bs[-1][0] + 4 * pitch, full.width)), full.height))
    lab_r = lab_c.rotate(-45, expand=True, fillcolor=(255, 255, 255))
    hs = ocr([sumbu, lab_r] + [im for _, im in pot] + [im.rotate(-90, expand=True) for _, im in pot])
    # kalibrasi sumbu dari angka tick
    ticks = []
    for t, c, x, y, w, h in hs[0]:
        if re.fullmatch(r"\d{1,3}(\.\d)?", t.strip()):
            ticks.append((float(t), y + h / 2))
    ticks = sorted(set(ticks))
    if len(ticks) < 3:
        return None, f"angka sumbu terbaca {len(ticks)} (<3)"
    n = len(ticks); mv = sum(t[0] for t in ticks) / n; my = sum(t[1] for t in ticks) / n
    sl = sum((t[0] - mv) * (t[1] - my) for t in ticks) / sum((t[0] - mv) ** 2 for t in ticks)   # piksel per satuan (negatif)
    ic = my - sl * mv
    sisa = max(abs(ic + sl * t[0] - t[1]) for t in ticks)
    if sisa > 0.01 * abs(sl) * 100 or sl >= 0:
        return None, f"tick sumbu tidak linear (sisa {sisa:.1f}px)"
    ymax = max(t[0] for t in ticks)
    # koordinat sumbu -> koordinat render penuh
    oy = max(ay0, 0)
    base_fit = ic + oy                                                     # y(0) menurut tick, koordinat penuh
    if abs(base_fit - dasar) > 0.02 * abs(sl) * 100:
        return None, f"dasar batang ({dasar:.0f}) tidak cocok dengan 0 sumbu ({base_fit:.0f})"
    toler = ymax / 100.0                                                   # 1% skala penuh
    # nilai OCR per batang
    kand = [[] for _ in bs]
    def tambah(box_x, t, yakin):
        v = angka(t)
        if v is None:
            return
        i = min(range(35), key=lambda i: abs(bs[i][0] - box_x))
        if abs(bs[i][0] - box_x) < 0.6 * pitch:
            kand[i].append((v, t.strip(), yakin))
    for j, (ox, im) in enumerate(pot):
        for t, c, x, y, w, h in hs[2 + j]:
            tambah(ox + x + w / 2, t, c)
        for t, c, x, y, w, h in hs[2 + len(pot) + j]:
            tambah(ox + y + h / 2, t, c)                                    # rotasi 90 searah jarum jam: x asli = y'
    # bacaan ulang per batang untuk batang yang belum punya angka yang cocok / seri: potongan satu batang, 0 dan 90 derajat
    tg = lambda b: (ic + oy - b[1]) / abs(sl)
    words = pg.get_text("words")
    def teks(i):   # angka di lapisan teks tepat di atas batang (bila ada): pembanding tambahan, bukan sumber
        return sorted({w[4] for w in words if re.fullmatch(r"\d{1,3}(\.\d{1,2})?", w[4]) and abs((w[0] + w[2]) / 2 - bs[i][0] / Z) < 0.4 * pitch / Z and w[3] < bs[i][1] / Z + 2})
    def suara_ok(i):
        v = {}
        for c in kand[i]:
            if abs(c[0] - tg(bs[i])) <= toler: v[c[1]] = v.get(c[1], 0) + 1
        o = sorted(v.items(), key=lambda kv: -kv[1])
        if not o or (len(o) > 1 and o[0][1] == o[1][1]):
            return False
        tk = teks(i)
        return not (len(tk) == 1 and float(tk[0]) != float(o[0][0]))
    for skala in (2, 3, 4):   # bacaan ulang per batang (potongan satu batang diperbesar, 0 dan 90 derajat) untuk yang belum cocok
        gagal = [i for i in range(35) if not suara_ok(i)]
        if not gagal:
            break
        cr = []
        for i in gagal:
            x0, x1 = int(bs[i][0] - 0.6 * pitch), int(bs[i][0] + 0.6 * pitch)
            c = full.crop((x0, int(max(bs[i][1] - 45 * Z, 0)), x1, int(bs[i][1] + 2)))
            cr.append((i, c.resize((c.width * skala // 2, c.height * skala // 2), Image.LANCZOS)))
        hr = ocr([c for _, c in cr] + [c.rotate(-90, expand=True) for _, c in cr])
        for j, (i, c) in enumerate(cr):
            for t, cf, x, y, w, h in hr[j] + hr[len(cr) + j]:
                v = angka(t)
                if v is not None:
                    kand[i].append((v, t.strip(), cf))
    # label: titik ujung kanan teks (dekat batang) dipetakan balik ke koordinat render penuh
    th = math.radians(45); cs, sn = math.cos(th), math.sin(th)
    w0, h0 = lab_c.size; w1, h1 = lab_r.size
    lx0 = int(max(bs[0][0] - 12 * pitch, 0))
    lab = []
    for t, c, x, y, w, h in hs[1]:
        dx, dy = x + w - w1 / 2, y + h / 2 - h1 / 2
        ax = dx * cs + dy * sn + w0 / 2 + lx0                              # kebalikan rotasi searah jarum jam 45 derajat
        k = cocok_prov(t)
        if k:
            lab.append((ax, t, k, c))
    lab.sort()
    return dict(bs=bs, kand=kand, lab=lab, toler=toler, sl=sl, ic=ic + oy, ymax=ymax, pitch=pitch), ""


def proses(p, pg, baris):
    info, galat = baca_halaman(pg, p)
    if info is None:
        baris.append(dict(halaman=p, urut=0, label_ocr="", kode_wilayah="", nama_wilayah="", nilai_ocr="", nilai_teks="", nilai_tinggi="", status="gagal", alasan=galat, sumbu_maks=""))
        return
    bs, lab = info["bs"], info["lab"]
    keys = [l[2] for l in lab]
    dobel = {k for k in keys if keys.count(k) > 1}
    lab_ok = len(lab) == 35 and not dobel
    off = statistics.median(l[0] - b[0] for l, b in zip(lab, bs)) if lab_ok else 0
    for i, b in enumerate(bs):
        tinggi = (info["ic"] - b[1]) / abs(info["sl"])
        alasan, status = [], "ok"
        l = lab[i] if lab_ok else None
        if l is None:
            status = "gagal"; alasan.append(f"label: {len(lab)} label provinsi terbaca, duplikat {sorted(dobel)}" if not lab_ok else "")
        elif abs((l[0] - off) - b[0]) > 0.5 * info["pitch"]:
            status = "gagal"; alasan.append("label tidak sejajar dengan batang")
        cd = [c for c in info["kand"][i] if abs(c[0] - tinggi) <= info["toler"]]
        if not cd:
            status = "gagal"; alasan.append(f"angka OCR {[c[1] for c in info['kand'][i]]} tidak cocok dengan tinggi batang {tinggi:.1f}")
        suara = {}
        for c in cd:
            suara[c[1]] = suara.get(c[1], 0) + 1
        urut_s = sorted(suara.items(), key=lambda kv: -kv[1])
        vals = {urut_s[0][0]} if urut_s and (len(urut_s) == 1 or urut_s[0][1] > urut_s[1][1]) else set()   # suara terbanyak; seri = gagal
        if cd and not vals:
            status = "gagal"; alasan.append(f"angka OCR berbeda antar bacaan {sorted(suara)}")
        k = l[2] if l else ""
        tk = sorted({w[4] for w in pg.get_text("words") if re.fullmatch(r"\d{1,3}(\.\d{1,2})?", w[4]) and abs((w[0] + w[2]) / 2 - b[0] / Z) < 0.4 * info["pitch"] / Z and w[3] < b[1] / Z + 2})
        if vals and len(tk) == 1 and abs(float(tk[0]) - float(next(iter(vals)))) > 1e-9:
            status = "gagal"; alasan.append(f"angka OCR {sorted(vals)} berbeda dari lapisan teks {tk}")
        baris.append(dict(halaman=p, urut=i + 1, label_ocr=l[1] if l else "", kode_wilayah=KANDIDAT[k][0] if k else "", nama_wilayah=KANDIDAT[k][1] if k else "",
                          nilai_ocr=sorted(vals)[0] if len(vals) == 1 else "", nilai_tinggi=f"{tinggi:.2f}", nilai_teks="|".join(tk), status=status, alasan="; ".join(a for a in alasan if a),
                          sumbu_maks=info["ymax"]))


def main():
    hal = [int(a) for a in sys.argv[1:]] or HALAMAN
    d = pymupdf.open(os.path.join(A.BUKU, "ssgi_2021.pdf"))
    lama = []
    if os.path.exists(KELUAR) and sys.argv[1:]:
        lama = [r for r in csv.DictReader(open(KELUAR)) if int(r["halaman"]) not in hal]
    baru = []
    for p in hal:
        proses(p, d[p - 1], baru)
        b = [r for r in baru if r["halaman"] == p]
        print(p, sum(r["status"] == "ok" for r in b), "ok dari", len(b), "|", next((r["alasan"] for r in b if r["status"] != "ok"), ""), flush=True)
    semua = sorted(lama + baru, key=lambda r: (int(r["halaman"]), int(r["urut"])))
    with open(KELUAR, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, KOLOM); w.writeheader(); w.writerows(semua)


if __name__ == "__main__":
    main()
