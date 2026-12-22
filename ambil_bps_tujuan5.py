#!/usr/bin/env python3
"""SDG tujuan 5 (kesetaraan gender) dari BPS WebAPI. Memakai fungsi ambil_bps.py (tidak menulis ulang).
  BPS_API_KEY_FILE=/path/key python3 ambil_bps_tujuan5.py ambil   # tulis data/<kode>.csv dan TAMBAH baris ke data/katalog.csv
  python3 ambil_bps_tujuan5.py cek                                 # assert + ringkasan + banding dengan seri UN
Katalog hanya ditambah (kode yang sudah ada dilewati); diagnostik.json dan berkas lain tidak disentuh."""
import csv, glob, json, os, sys
from collections import defaultdict
from datetime import date
import ambil_bps as B

NAS = dict(wil="nasional")  # tabel tanpa wilayah: sumbu vervar (jenis kelamin, kuintil, ...) masuk ke rincian
D = []
def add(kode, var, nama, seri, **kw): D.append(dict(kode=kode, var=var, nama=nama, seri=seri, **kw))

P = "Papua dipecah: 34 provinsi sampai 2023, 38 mulai 2024."
KK = "Memuat baris kab/kota, provinsi (kode kelipatan 100) dan nasional (INDONESIA)."
SK = "Susenas KOR"
# --- 5.2 kekerasan terhadap perempuan (SPHPN; hanya nasional)
add("kekerasan_perempuan_nasional", 1375, "Perempuan 15-64 tahun mengalami kekerasan oleh pasangan/mantan pasangan 12 bulan terakhir, menurut jenis kekerasan (5.2.1)", "SPHPN (tabel 1375)", persen=True, satuan="Persen", **NAS)
add("kekerasan_perempuan_nasional", 1378, "Perempuan 15-64 tahun mengalami kekerasan oleh pasangan, ringkasan (5.2.1)", "SPHPN 2016 (tabel 1378)", **NAS)
add("kekerasan_perempuan_nasional", 1362, "Perempuan 15-64 tahun mengalami kekerasan seksual oleh bukan pasangan 12 bulan terakhir (5.2.2)", "SPHPN (tabel 1362)", persen=True, satuan="Persen", **NAS)
add("kekerasan_perempuan_nasional", 1823, "Kasus dan persentase korban kekerasan terhadap perempuan yang mendapat layanan komprehensif (terkait 5.2)", "Kementerian PPPA (tabel 1823)", **NAS)
add("kekerasan_perempuan_nasional", 1414, "Penanganan pengaduan pelanggaran HAM perempuan terutama kekerasan terhadap perempuan (terkait 5.2)", "Komnas HAM (tabel 1414)", satuan="Kasus", **NAS)
# --- 5.3.1 perkawinan anak
add("perkawinan_anak_provinsi", 1360, "Perempuan 20-24 tahun berstatus kawin/hidup bersama sebelum umur 18 tahun, provinsi (5.3.1)", "Susenas (tabel 1360)", persen=True, satuan="Persen", catatan=P)
add("perkawinan_anak_nasional", 1358, "Perempuan 20-24 tahun kawin/hidup bersama sebelum umur 15 tahun, nasional (5.3.1)", "Susenas (tabel 1358)", persen=True, satuan="Persen", **NAS)
add("perkawinan_anak_nasional", 1359, "Idem sebelum umur 15, menurut daerah, nasional (5.3.1)", "Susenas (tabel 1359)", persen=True, satuan="Persen", **NAS)
add("perkawinan_anak_nasional", 1361, "Idem sebelum umur 18, menurut daerah, nasional (5.3.1)", "Susenas (tabel 1361)", persen=True, satuan="Persen", **NAS)
for v, u, n in ((2702, 15, "kuintil pengeluaran"), (2704, 15, "kelompok pengeluaran"), (2706, 15, "tingkat pendidikan"), (2710, 15, "status disabilitas"),
                (2711, 18, "kuintil pengeluaran"), (2715, 18, "kelompok pengeluaran"), (2717, 18, "tingkat pendidikan"),
                (2720, 18, "tingkat pendidikan kepala rumah tangga"), (2721, 18, "status disabilitas")):
    add("perkawinan_anak_nasional", v, f"Perempuan 20-24 tahun kawin/hidup bersama sebelum umur {u}, menurut {n}, nasional (5.3.1*)", f"BPS SDGs 2025 (tabel {v})", persen=True, satuan="Persen", **NAS)
add("melahirkan_pertama_muda_kabkota", 2198, "Perempuan pernah kawin 15-49 tahun yang melahirkan anak lahir hidup pertama sebelum umur 20 tahun, kab/kota (terkait 5.3)", "Susenas (tabel 2198)", satuan="Proporsi (0-1)",
    catatan="Bukan indikator 5.3.1 (perkawinan) tetapi melahirkan pertama usia muda. Judul BPS: Proporsi; satuan tidak tertulis di API, nilai 0,03-0,54 sehingga dibaca sebagai pecahan 0-1 (bukan persen); belum diverifikasi ke publikasi BPS. " + KK)
# --- 5.5.1 keterwakilan perempuan
add("parlemen_nasional", 2480, "Anggota DPR menurut jenis kelamin, nasional (5.5.1)", "KPU/DPR (tabel 2480)", satuan="Orang", **NAS)
add("parlemen_nasional", 1337, "Persentase kursi diduduki perempuan di DPR dan DPRD, nasional (5.5.1)", "BPS (tabel 1337)", persen=True, satuan="Persen", **NAS)
add("parlemen_nasional", 1408, "Jumlah dan persentase anggota DPRD menurut jenis kelamin, nasional (5.5.1)", "BPS (tabel 1408)", catatan="Satuan campur: rincian ... | Jumlah = orang, ... | Persentase = persen.", **NAS)
add("dpd_provinsi", 166, "Anggota DPD menurut provinsi dan jenis kelamin (terkait 5.5.1)", "KPU (tabel 166)", catatan="Satuan tidak tertulis di API (orang). " + P)
add("idg_komponen_kabkota", 464, "Keterlibatan perempuan di parlemen (DPR/DPRD), kab/kota (komponen IDG, 5.5.1)", "Komponen IDG (tabel 464)", persen=True, satuan="Persen", catatan="Angka primer komponen IDG. " + KK)
add("idg_komponen_kabkota", 466, "Perempuan sebagai tenaga profesional, kab/kota (komponen IDG)", "Komponen IDG (tabel 466)", persen=True, satuan="Persen", catatan="Angka primer komponen IDG.")
add("idg_komponen_kabkota", 467, "Sumbangan pendapatan perempuan, kab/kota (komponen IDG dan IPG)", "Komponen IDG (tabel 467)", persen=True, satuan="Persen", catatan="Angka primer; tabel BPS memuat sumbangan pendapatan perempuan terhadap total.")
# --- 5.5.2 manajerial
add("manajerial_provinsi", 2003, "Proporsi perempuan di posisi manajerial menurut provinsi (5.5.2)", "Sakernas (tabel 2003)", persen=True, satuan="Persen", catatan="Satuan tidak tertulis di API. " + P)
add("manajerial_nasional", 2004, "Perempuan di posisi manajerial menurut daerah, nasional (5.5.2)", "Sakernas (tabel 2004)", persen=True, satuan="Persen", **NAS)
add("manajerial_nasional", 2006, "Perempuan di posisi manajerial menurut tingkat pendidikan, nasional (5.5.2)", "Sakernas (tabel 2006)", persen=True, satuan="Persen", **NAS)
add("manajerial_nasional", 2007, "Perempuan di posisi manajerial menurut status perkawinan, nasional (5.5.2)", "Sakernas (tabel 2007)", persen=True, satuan="Persen", **NAS)
add("manajerial_nasional", 2724, "Perempuan di posisi manajerial menurut status disabilitas, nasional (5.5.2*)", "BPS SDGs 2025 (tabel 2724)", persen=True, satuan="Persen", **NAS)
add("manajerial_nasional", 1334, "Distribusi jabatan manajer menurut jenis kelamin, nasional (5.5.2)", "Sakernas (tabel 1334)", persen=True, satuan="Persen", **NAS)
# --- 5.b.1 telepon seluler
add("telepon_seluler_provinsi", 1221, "Individu yang menguasai/memiliki telepon genggam menurut provinsi (5.b.1)", "Susenas KOR (tabel 1221)", persen=True, satuan="Persen", catatan="Tidak terpilah jenis kelamin di tingkat provinsi (hanya total). " + P)
add("telepon_seluler_nasional", 1224, "Individu yang memiliki telepon genggam menurut jenis kelamin, nasional (5.b.1)", "Susenas KOR (tabel 1224)", persen=True, satuan="Persen", **NAS)
add("telepon_seluler_nasional", 1222, "Individu yang memiliki telepon genggam menurut kelompok umur, nasional (5.b.1)", "Susenas KOR (tabel 1222)", persen=True, satuan="Persen", **NAS)
add("telepon_seluler_nasional", 2727, "Individu yang memiliki telepon genggam menurut tingkat pendidikan, nasional (5.b.1*)", "BPS SDGs 2025 (tabel 2727)", persen=True, satuan="Persen", **NAS)
add("telepon_seluler_nasional", 2728, "Individu yang memiliki telepon genggam menurut kuintil pengeluaran, nasional (5.b.1*)", "BPS SDGs 2025 (tabel 2728)", persen=True, satuan="Persen", **NAS)
add("telepon_seluler_nasional", 2729, "Individu yang memiliki telepon genggam menurut status disabilitas, nasional (5.b.1*)", "BPS SDGs 2025 (tabel 2729)", persen=True, satuan="Persen", **NAS)
# --- indeks gender dan komponen
add("ipg_kabkota", 463, "Indeks Pembangunan Gender (IPG), kab/kota", "IPM metode baru (tabel 463)", satuan="Indeks",
    catatan="Turunan: IPG = IPM perempuan / IPM laki-laki x 100 (dicek di cek). Satuan tidak tertulis di API. " + KK)
add("ipg_kabkota", 2272, "Indeks Pembangunan Gender, UHH hasil SP2020 Long Form, kab/kota", "IPM metode baru, UHH SP2020 LF (tabel 2272)", satuan="Indeks",
    catatan="Seri revisi; tumpang tindih tahun dengan var 463 tetapi angka berbeda, jangan digabung.")
add("idg_kabkota", 468, "Indeks Pemberdayaan Gender (IDG), kab/kota", "IPM metode baru (tabel 468)", satuan="Indeks", catatan="Turunan dari komponen idg_komponen_kabkota. " + KK)
add("ikg_kabkota", 2196, "Indeks Ketimpangan Gender (IKG), kab/kota", "IKG (tabel 2196)", satuan="Indeks (0-1)", catatan="Makin kecil makin setara. Satuan tidak tertulis di API. " + KK)
add("ipm_jenis_kelamin_kabkota", 462, "IPM menurut jenis kelamin, kab/kota", "IPM metode baru (tabel 462)", satuan="Indeks", catatan="Turunan dari komponen (AHH, HLS, RLS, pengeluaran per jenis kelamin). " + KK)
add("ipm_jenis_kelamin_kabkota", 2271, "IPM menurut jenis kelamin, UHH hasil SP2020 LF, kab/kota", "IPM metode baru, UHH SP2020 LF (tabel 2271)", satuan="Indeks", catatan="Seri revisi; jangan digabung dengan var 462.")
add("ahh_jenis_kelamin_kabkota", 455, "Angka harapan hidup menurut kab/kota dan jenis kelamin (komponen IPG)", "IPM metode baru (tabel 455)", satuan="Tahun", catatan="Angka primer komponen. " + KK)
add("ahh_jenis_kelamin_kabkota", 2273, "Umur harapan hidup saat lahir menurut provinsi dan jenis kelamin, UHH hasil SP2020 LF", "UHH SP2020 LF (tabel 2273)", satuan="Tahun", catatan="Seri revisi; jangan digabung dengan var 455. " + P)
add("pengeluaran_jenis_kelamin_kabkota", 461, "Pengeluaran per kapita disesuaikan menurut jenis kelamin, kab/kota (komponen IPG)", "IPM metode baru (tabel 461)", satuan="Ribu Rupiah/Orang/Tahun", catatan="Angka primer komponen (hasil estimasi BPS dari Susenas dan Sakernas, bukan angka survei langsung). " + KK)
add("tpak_jenis_kelamin_kabkota", 2200, "TPAK menurut jenis kelamin, kab/kota", "Sakernas (tabel 2200)", persen=True, satuan="Persen", catatan="Satuan tidak tertulis di API. " + KK)
add("upah_jam_jenis_kelamin_nasional", 1174, "Upah rata-rata per jam pekerja menurut jenis kelamin, nasional (8.5.1)", "Sakernas (tabel 1174)", satuan="Rupiah/Jam", **NAS)
# RLS dan HLS menurut jenis kelamin (var 459, 457) sudah ada di rls_kabkota.csv dan hls_kabkota.csv (tujuan 4), tidak diambil ulang.
KODES = list(dict.fromkeys(c["kode"] for c in D))
RENT = {"rls": (0, 20), "hls": (0, 25)}


def ambil():
    B.KEY = B._key()
    if not B.KEY: sys.exit("Set BPS_API_KEY_FILE")
    os.makedirs(B.RAW, exist_ok=True)
    kp = os.path.join(B.DATA, "katalog.csv")
    ada = {r[0] for r in list(csv.reader(open(kp, encoding="utf-8")))[1:]}
    hari = date.today().isoformat(); baru = []; diagall = {}
    for kode in KODES:
        if kode in ada: print("lewati (sudah di katalog)", kode); continue
        rows_k = []; kat_k = []
        for cfg in [c for c in D if c["kode"] == kode]:
            rows, diag = B.ambil_cfg(cfg)
            diagall[f"{kode}:{cfg['var']}"] = diag
            if rows is None: print("GAGAL", kode, cfg["var"]); continue
            ths = sorted({r[4] for r in rows})
            catat = [cfg.get("catatan", "")]
            if diag["kosong"]: catat.append("Tahun terdaftar tanpa data: " + ",".join(diag["kosong"]))
            if diag["gagal"]: catat.append("Tahun gagal diunduh: " + ",".join(diag["gagal"]))
            if diag["tidak_cocok"]: catat.append(f"{len(diag['tidak_cocok'])} berkas-tahun: kunci cocok != isi datacontent")
            if diag["bukan_angka"]: catat.append(f"{diag['bukan_angka']} nilai bukan angka dilewati")
            kat_k.append([kode, cfg["nama"], cfg["var"], diag["judul"], cfg.get("satuan") or diag["satuan"],
                          "+".join(sorted({r[2] for r in rows})), ths[0] if ths else "", ths[-1] if ths else "", len(rows),
                          "; ".join(sorted({r[7] for r in rows})), " ".join(c for c in catat if c),
                          f"{B.BASE}list/model/data/lang/ind/domain/0000/var/{cfg['var']}/th/{{th_id}}", hari])
            rows_k += rows
            print(f"{kode} var {cfg['var']}: {len(rows)} nilai, {ths[0] if ths else '-'}-{ths[-1] if ths else '-'}"
                  f"{' kosong=' + str(diag['kosong']) if diag['kosong'] else ''}{' gagal=' + str(diag['gagal']) if diag['gagal'] else ''}", flush=True)
        if rows_k:
            rows_k.sort(key=lambda r: (r[8], r[7], r[0], r[3], r[4], r[5]))
            with open(os.path.join(B.DATA, f"{kode}.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f); w.writerow(B.COLS); w.writerows(rows_k)
            baru += kat_k
    if baru:
        with open(kp, "a", newline="", encoding="utf-8") as f:  # hanya menambah
            csv.writer(f).writerows(baru)
    json.dump(diagall, open(os.environ.get("DIAG_OUT", "/dev/null"), "w"), ensure_ascii=False)
    if B.GAGAL: print("Permintaan gagal:", [g[0] for g in B.GAGAL])


# rentang wajar per var di luar persen (atas nama berkas): IPG boleh >100 (perempuan lebih tinggi dari laki-laki)
RENT = {463: (0, 150), 2272: (0, 150), 468: (0, 100), 2196: (0, 1), 462: (0, 100), 2271: (0, 100), 455: (30, 95), 2273: (30, 95), 461: (0, 1e5)}


def cek():
    UN = [r for r in csv.DictReader(open(os.path.join(B.DATA, "sdg_nasional_un.csv"), encoding="utf-8")) if r["indikator"].startswith("5.")]
    print("== 1. duplikat, angka, rentang")
    tot = 0
    for kode in KODES:
        R = B.baca(kode); tot += len(R)
        ks = [(r["kode_wilayah"], r["rincian"], r["tahun"], r["periode"], r["seri"], r["var_id"]) for r in R]
        assert len(ks) == len(set(ks)), f"duplikat di {kode}"
        for r in R:
            c = next(c for c in D if c["kode"] == kode and c["var"] == int(r["var_id"])); x = float(r["nilai"])
            if c.get("persen"): assert 0 <= x <= 100, (kode, r)
            if c["var"] in RENT: assert RENT[c["var"]][0] <= x <= RENT[c["var"]][1], (kode, r)
        nol = defaultdict(int)
        for r in R:
            if float(r["nilai"]) == 0: nol[r["var_id"]] += 1
        print(f"OK {kode}: {len(R)} baris" + (f"; nilai 0 per var (tidak dikoreksi): {dict(nol)}" if nol else ""))
    print(f"total {tot} baris di {len(KODES)} berkas, tanpa duplikat, semua numerik, persen 0-100, indeks dalam rentang")
    print("== 2. jumlah wilayah per tahun (var tingkat: tahun:jumlah)")
    for kode in KODES:
        per = defaultdict(lambda: defaultdict(set))
        for r in B.baca(kode): per[(r["var_id"], r["tingkat"])][int(r["tahun"])].add(r["kode_wilayah"])
        for (v, tk), by in sorted(per.items()):
            if tk != "nasional": print(f"{kode} var{v} {tk}: ", " ".join(f"{y}:{len(s)}" for y, s in sorted(by.items())))
    print("== 3. konsistensi internal")
    for v, a, b in ((2480, "Laki-laki", "Perempuan"), (1408, "Laki-laki | Jumlah", "Perempuan | Jumlah")):
        R = {(r["rincian"], r["tahun"]): float(r["nilai"]) for r in B.baca("parlemen_nasional") if r["var_id"] == str(v)}
        tt = "Laki-laki + Perempuan" if v == 2480 else "Total | Jumlah"
        for (rc, th), x in R.items():
            if rc == a: assert R[(b, th)] + x == R[(tt, th)], (v, th)
    print("OK DPR (2480) dan DPRD (1408): laki-laki + perempuan = total")
    G = {}
    for r in B.baca("manajerial_nasional"):
        if r["var_id"] == "1334": G[(r["rincian"], r["tahun"])] = float(r["nilai"])
    assert all(abs(G[("Laki - Laki", t)] + G[("Perempuan", t)] - 100) < 0.02 for _, t in G), "1334 tidak 100"
    print("OK distribusi manajer (1334): L + P = 100")
    IPM = {}
    for r in B.baca("ipm_jenis_kelamin_kabkota"):
        if r["var_id"] == "462": IPM[(r["kode_wilayah"], r["tahun"], r["rincian"])] = float(r["nilai"])
    sel = []
    for r in B.baca("ipg_kabkota"):
        if r["var_id"] != "463": continue
        l = IPM.get((r["kode_wilayah"], r["tahun"], "Laki-laki")); p = IPM.get((r["kode_wilayah"], r["tahun"], "Perempuan"))
        if l and p: sel.append((abs(100 * p / l - float(r["nilai"])), r["kode_wilayah"], r["wilayah"], r["tahun"], float(r["nilai"]), round(100 * p / l, 2)))
    sel.sort(reverse=True)
    print(f"IPG (463) vs 100 x IPM perempuan / IPM laki-laki (462): {len(sel)} pasangan, selisih mutlak maks {sel[0][0]:.2f}, median {sel[len(sel)//2][0]:.3f}; "
          f"{sum(1 for x in sel if x[0] > 0.1)} pasangan selisih > 0,1; 3 terbesar {[x[1:] for x in sel[:3]]}")
    print("== 4. banding nasional dengan seri UN (sdg_nasional_un.csv) dan angka resmi BPS")
    def un(kd, th, kunci=""):
        return [(r["rincian"][:60], r["nilai"]) for r in UN if r["seri_kode"] == kd and r["tahun"] == str(th) and kunci in r["rincian"]]
    def bps(kode, var, rinc, th):
        return [r["nilai"] for r in B.baca(kode) if r["var_id"] == str(var) and r["rincian"] == rinc and r["tahun"] == str(th) and r["tingkat"] == "nasional"]
    print("DPR % perempuan: BPS 1337 2019", bps("parlemen_nasional", 1337, "DPR", 2019), "| 2480 hitung 2019", round(100 * 120 / 575, 2), "2024", round(100 * 129 / 580, 2),
          "| UN SG_GEN_PARL 2019", un("SG_GEN_PARL", 2019), "2024", un("SG_GEN_PARL", 2024))
    print("Manajerial 5.5.2: BPS 2004 2023", bps("manajerial_nasional", 2004, "Perkotaan + Perdesaan", 2023), "| UN IC_GEN_MGTL 2023", un("IC_GEN_MGTL", 2023), "2019", un("IC_GEN_MGTL", 2019), "BPS 2019", bps("manajerial_nasional", 2004, "Perkotaan + Perdesaan", 2019))
    print("Telepon 5.b.1 BPS 1224 2023:", [(r["rincian"], r["nilai"]) for r in B.baca("telepon_seluler_nasional") if r["var_id"] == "1224" and r["tahun"] == "2023"], "| UN IT_MOB_OWN 2023", un("IT_MOB_OWN", 2023))
    print("Kekerasan 5.2.1: BPS 1375 2021 Fisik/Seksual/Emosional", bps("kekerasan_perempuan_nasional", 1375, "Fisik/Seksual/Emosional", 2021), "2016", bps("kekerasan_perempuan_nasional", 1375, "Fisik/Seksual/Emosional", 2016), "| UN VC_VAW_MARR", un("VC_VAW_MARR", 2023), "| BPS 1378 2016 fisik/seksual", bps("kekerasan_perempuan_nasional", 1378, "Kekerasan fisik dan/atau seksual", 2016))
    print("Kekerasan 5.2.2: BPS 1362 Total 2021", bps("kekerasan_perempuan_nasional", 1362, "Total", 2021), "| UN VC_VAW_NONMARR", un("VC_VAW_NONMARR", 2023))
    print("Perkawinan <18 th (nasional dari 1360):", {r["tahun"]: r["nilai"] for r in B.baca("perkawinan_anak_provinsi") if r["tingkat"] == "nasional"}, "| UN SP_DYN_MRBF18 2017", un("SP_DYN_MRBF18", 2017), "| BPS 1361 2017", bps("perkawinan_anak_nasional", 1361, "Perkotaan + Perdesaan", 2017))
    print("Perkawinan <15 th (1358):", {r["tahun"]: r["nilai"] for r in B.baca("perkawinan_anak_nasional") if r["var_id"] == "1358"}, "| UN SP_DYN_MRBF15 2017", un("SP_DYN_MRBF15", 2017))
    print("IPG nasional (463):", {r["tahun"]: r["nilai"] for r in B.baca("ipg_kabkota") if r["var_id"] == "463" and r["tingkat"] == "nasional"})


if __name__ == "__main__":
    {"ambil": ambil, "cek": cek}[sys.argv[1]]()
