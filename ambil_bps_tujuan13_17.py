#!/usr/bin/env python3
"""SDG tujuan 13-17 (iklim, laut, daratan, kelembagaan, kemitraan). Memakai fungsi ambil_bps.py (tidak menulis ulang).
Jalankan dengan `python3 -I` (berkas unduhan tidak dipercaya):
  BPS_API_KEY_FILE=/path/key python3 -I ambil_bps_tujuan13_17.py ambil [kode ...]  # BPS WebAPI -> data/<kode>.csv
  python3 -I ambil_bps_tujuan13_17.py djpk       # APBD per pemda dari portal DJPK Kemenkeu (non-BPS), data/raw/tujuan13_17/djpk/
  python3 -I ambil_bps_tujuan13_17.py gfw        # Global Forest Watch (non-BPS): unduhan IDN.xlsx -> CSV
  python3 -I ambil_bps_tujuan13_17.py cek        # assert + ringkasan + banding dengan UN / angka resmi
Katalog TIDAK ditulis ke data/katalog.csv; barisnya ke berkas fragmen (KAT_OUT) untuk digabung manual.
Berkas data/<kode>.csv yang sudah ada dan bukan milik skrip ini tidak ditimpa."""
import csv, json, os, re, sys, time, urllib.request, urllib.error
from collections import defaultdict
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # python3 -I tidak menaruh folder skrip di sys.path
import ambil_bps as B

KAT_OUT = "data/raw/katalog_tujuan13_17.csv"
RAW13 = os.path.join(B.RAW, "tujuan13_17")
NAS = dict(wil="nasional")
D = []
def add(kode, var, nama, seri, **kw): D.append(dict(kode=kode, var=var, nama=nama, seri=seri, **kw))

P = "Papua dipecah: 34 provinsi sampai 2023, 38 mulai 2024."
KP = dict(kodefix=True)  # kode wilayah sumber bukan kode BPS -> dipetakan lewat nama provinsi

# --- Tujuan 13
add("emisi_grk_sektor_nasional", 2287, "Emisi gas rumah kaca menurut jenis gas dan lapangan usaha (akun fisik), nasional (13.2.2, pendukung)", "BPS, Neraca Fisik Emisi GRK (tabel 2287)", satuan="Ribu Ton CO2", **NAS,
    catatan="Akun fisik emisi menurut gas (CO2, CH4, N2O, total) dan sektor, bukan inventarisasi nasional KLHK; angka tidak boleh disamakan dengan emisi_grk_nasional (UN).")
add("desa_mitigasi_bencana_provinsi", 971, "Desa/kelurahan menurut upaya antisipasi/mitigasi bencana alam (peringatan dini, perlengkapan keselamatan, jalur evakuasi), provinsi (13.1)", "BPS, PODES (tabel 971)", satuan="Desa",
    catatan="Terkait bencana: kemungkinan tumpang tindih dengan data tujuan 9-12; dipertahankan karena termasuk ide tujuan 13. Hanya provinsi (kab/kota tidak ada di API). " + P)
# --- Tujuan 14
add("perikanan_tangkap_provinsi", 1054, "Produksi perikanan tangkap subsektor laut menurut provinsi (14.7, pendukung)", "BPS/KKP, statistik perikanan tangkap (tabel 1054)", satuan="Ton", catatan="Perikanan laut. Hanya provinsi. " + P)
add("perikanan_tangkap_provinsi", 1055, "Produksi perikanan tangkap subsektor perairan umum menurut provinsi (14.7, pendukung)", "BPS/KKP, statistik perikanan tangkap (tabel 1055)", satuan="Ton", catatan="Perairan umum daratan; jumlah dengan var 1054 = produksi tangkap total (tabel 1506 tidak diambil, isinya sama).")
add("perikanan_budidaya_provinsi", 1509, "Produksi perikanan budidaya menurut provinsi dan jenis budidaya (14.7, pendukung)", "BPS/KKP, statistik perikanan budidaya (tabel 1509)", satuan="Ton", catatan="Rincian = jenis budidaya. " + P)
add("perikanan_budidaya_provinsi", 1510, "Nilai produksi perikanan budidaya menurut provinsi dan jenis budidaya", "BPS/KKP, statistik perikanan budidaya (tabel 1510)", satuan="Ribu Rupiah", catatan="Rincian = jenis budidaya.")
add("perikanan_nasional", 1128, "Produksi perikanan menurut subsektor, nasional", "BPS/KKP (tabel 1128)", satuan="Ribu Ton", **NAS, catatan="Berhenti di 2018; tabel BPS yang lebih baru adalah perikanan_tangkap_provinsi dan perikanan_budidaya_provinsi.")
add("konservasi_perairan_nasional", 1289, "Kawasan konservasi perairan menurut jenis, nasional (14.5.1)", "BPS/KKP (tabel 1289)", satuan="Hektar", **NAS,
    catatan="Judul BPS 'Jumlah Kawasan Konservasi Perairan' tetapi satuan API Hektar; apakah nilai luas atau jumlah belum diverifikasi (lihat cek).")
add("konservasi_perairan_nasional", 1805, "Luas kawasan konservasi perairan yang dikelola berkelanjutan, nasional (14.5.1)", "BPS/KKP (tabel 1805)", satuan="Juta Hektar", **NAS, catatan="Hanya 2013-2016.")
# --- Tujuan 15
def seri_lahan(th, per): return "KLHK penutupan lahan, data 2014-2018" if th <= 2018 else "KLHK penutupan lahan, data 2023 (rekalkulasi)"
add("tutupan_lahan_provinsi", 1304, "Luas daratan di dalam dan di luar kawasan hutan menurut provinsi, dari peta penutupan lahan KLHK (15.1.1)", seri_lahan, satuan="Ribu Hektar",
    catatan="Tabel BPS 1304 (sumber KLHK, penutupan lahan). Rincian = Kawasan Hutan | Di Luar Kawasan Hutan (APL) | Jumlah. PATAH SERI: nasional Kawasan Hutan 120,4 juta ha (2018) menjadi 96,2 juta ha (2023) padahal Jumlah daratan sama (187,8 juta ha); nilai 2023 mendekati luas berhutan (UN AG_LND_FRST 50,9% = 95,6 juta ha), bukan luas kawasan hutan resmi; jangan disambung. Jumlah DI Yogyakarta 2016 (3194) sepuluh kali lipat jumlah komponennya (319,4), tampak salah ketik sumber. " + P)
add("lahan_kritis_provinsi", 588, "Luas lahan kritis dan sangat kritis menurut provinsi (15.3)", "BPS/KLHK, lahan kritis (tabel 588)", satuan="Hektar", catatan="Hanya 2006-2018. " + P)
add("reboisasi_provinsi", 84, "Luas kegiatan reboisasi menurut provinsi (15.2)", "BPS/KLHK (tabel 84)", satuan="Hektar", catatan="Hingga 2019. " + P)
add("hph_provinsi", 114, "Luas areal perusahaan hak pengusahaan hutan (HPH) menurut provinsi (15.2)", "BPS/KLHK (tabel 114)", satuan="Hektar", catatan="Hingga 2017. " + P)
add("perhutanan_sosial_nasional", 1785, "Capaian luas perhutanan sosial per skema, nasional (15.2)", "BPS/KLHK (tabel 1785)", satuan="Ribu Hektar", **NAS, catatan="Rincian | Jumlah / Persentase. Hanya 2017-2018.")
# --- Tujuan 16
add("tindak_pidana_polda", 101, "Jumlah tindak pidana (kejahatan) menurut kepolisian daerah (Polda) (16.1)", "BPS/Polri, Statistik Kriminal (tabel 101)", satuan="Kasus", **KP,
    catatan="Basis wilayah = Polda, bukan provinsi: Polda Metro Jaya meliputi DKI dan sebagian Jawa Barat/Banten (dipetakan ke kode DKI Jakarta); sebelum berdiri, Polda baru termasuk Polda induk; Polda Papua dan Papua Barat 2024-2025 mencakup provinsi pemekaran. Satuan tidak tertulis di API (kasus).")
add("tindak_pidana_polda", 299, "Risiko penduduk terkena tindak pidana per 100.000 penduduk menurut Polda (16.1)", "BPS/Polri, Statistik Kriminal (tabel 299)", satuan="Per 100.000 penduduk", **KP, catatan="Basis Polda, lihat catatan var 101. Satuan dari judul.")
add("tindak_pidana_polda", 297, "Persentase penyelesaian tindak pidana menurut Polda", "BPS/Polri, Statistik Kriminal (tabel 297)", satuan="Persen", **KP, catatan="Basis Polda, lihat catatan var 101. Rasio kasus selesai terhadap kasus tahun berjalan, sehingga bisa melebihi 100 (kasus tunggakan tahun lalu ikut diselesaikan).")
add("korban_kejahatan_provinsi", 1311, "Proporsi penduduk yang menjadi korban kejahatan kekerasan 12 bulan terakhir menurut provinsi (16.1.3)", "Susenas Modul Keamanan (tabel 1311)", persen=True, satuan="Persen", catatan="Susenas; tidak setiap tahun sama modulnya. " + P)
add("korban_kejahatan_provinsi", 2740, "Proporsi korban kekerasan 12 bulan terakhir yang melapor ke polisi menurut provinsi (16.3.1)", "Susenas Modul Keamanan (tabel 2740)", persen=True, satuan="Persen", catatan=P)
add("ipak_nasional", 635, "Indeks Perilaku Anti Korupsi (IPAK) menurut dimensi, nasional (16.5)", "BPS, SPAK (tabel 635)", satuan="Indeks (0-5)", **NAS, catatan="Rincian = Indeks Persepsi | Indeks Pengalaman | IPAK. Skala 0-5; satuan tidak tertulis di API. Tidak ada tabel IPAK per provinsi di API.")
add("idi_provinsi", 598, "Indeks Demokrasi Indonesia (IDI) menurut provinsi, metode lama (16.7)", "BPS, IDI metode lama (tabel 598)", satuan="Indeks (0-100)", catatan="Metode lama 2009-2020; tidak sebanding dengan metode baru (idi_metode_baru_provinsi). " + P)
add("idi_provinsi", 599, "Indeks Demokrasi Indonesia menurut aspek dan provinsi, metode lama", "BPS, IDI metode lama (tabel 599)", satuan="Indeks (0-100)", catatan="Aspek: kebebasan sipil, hak politik, lembaga demokrasi.")
add("idi_metode_baru_provinsi", 2159, "Indeks Demokrasi Indonesia menurut provinsi, metode baru (16.7)", "BPS, IDI metode baru (tabel 2159)", satuan="Indeks (0-100)", **KP, catatan="Metode baru 2021-2025; tidak sebanding dengan metode lama. Kode sumber 2 digit dipetakan ke kode BPS 4 digit lewat nama.")
add("idi_metode_baru_provinsi", 2160, "Aspek Indeks Demokrasi Indonesia menurut provinsi, metode baru", "BPS, IDI metode baru (tabel 2160)", satuan="Indeks (0-100)", **KP, catatan="Aspek: kebebasan, kesetaraan, kapasitas lembaga demokrasi.")
add("idi_metode_baru_provinsi", 2161, "Indeks Demokrasi Indonesia (IDI) nasional, pusat, dan provinsi (rata-rata), metode baru", "BPS, IDI metode baru (tabel 2161)", satuan="Indeks (0-100)", **NAS, rinc=["vervar"], catatan="Nasional = gabungan pusat dan provinsi; tingkat nasional, bukan per provinsi.")
add("akta_kelahiran_provinsi", 1827, "Anak 0-4 tahun yang memiliki akta kelahiran menurut provinsi (16.9.1)", "Susenas (tabel 1827)", persen=True, satuan="Persen", catatan="Kab/kota tidak ada di API. " + P)
add("akta_kelahiran_provinsi", 1831, "Anak 0-17 tahun yang memiliki akta kelahiran menurut provinsi (16.9.1)", "Susenas (tabel 1831)", persen=True, satuan="Persen", catatan="Berhenti 2023; var 2014 memperpanjang ke 2025 (tabel BPS lain, bandingkan di cek).")
add("akta_kelahiran_provinsi", 2014, "Cakupan kepemilikan akta kelahiran penduduk 0-17 tahun menurut provinsi", "Susenas (tabel 2014)", persen=True, satuan="Persen", catatan="Satuan tidak tertulis di API (nilai 0-100, dibaca persen). Tabel berbeda dari 1831.")
add("akta_kelahiran_provinsi", 1570, "Penduduk 0-17 tahun 40% terbawah yang memiliki akta lahir menurut provinsi", "Susenas (tabel 1570)", persen=True, satuan="Persen", catatan="Kelompok 40% pengeluaran terbawah.")
add("narapidana_provinsi", 2828, "Jumlah narapidana menurut jenis kelamin dan provinsi (16.3.2, pendukung)", "BPS/Ditjen PAS (tabel 2828)", satuan="Orang", **KP, catatan="Narapidana (bukan tahanan), per kanwil pemasyarakatan; 33 provinsi (belum ada pemekaran Papua). Provinsi pemekaran tidak ada.")
# --- Tujuan 17
add("akses_tik_provinsi", 406, "Penduduk 5 tahun ke atas yang mengakses internet dalam 3 bulan terakhir menurut provinsi dan daerah (17.8.1)", "Susenas (tabel 406)", persen=True, satuan="Persen", catatan="Rincian = perkotaan/perdesaan. Hanya provinsi; kab/kota tidak ada di API. " + P)
add("akses_tik_provinsi", 398, "Rumah tangga yang mengakses internet dalam 3 bulan terakhir menurut provinsi dan daerah", "Susenas (tabel 398)", persen=True, satuan="Persen", catatan=P)
add("akses_tik_provinsi", 396, "Rumah tangga yang memiliki/menguasai komputer menurut provinsi dan daerah", "Susenas (tabel 396)", persen=True, satuan="Persen", catatan=P)
add("akses_tik_provinsi", 395, "Penduduk yang memiliki/menguasai telepon seluler menurut provinsi dan daerah", "Susenas (tabel 395)", persen=True, satuan="Persen",
    catatan="Seri lama berbeda dari telepon_seluler_provinsi (var 1221, SDGs 5.b.1).")
add("apbd_kabkota_agregat", 787, "Realisasi penerimaan pemerintah kab/kota seluruh Indonesia menurut jenis, format lama (PAD dsb)", "BPS, Statistik Keuangan Pemerintah Daerah (tabel 787)", satuan="Ribu Rupiah", **NAS, rinc=["vervar"],
    catatan="AGREGAT seluruh kab/kota menurut jenis akun, bukan per daerah (per daerah: lihat apbd_djpk_pemda). 2006-2021.")
add("apbd_kabkota_agregat", 127, "Realisasi pengeluaran pemerintah kab/kota seluruh Indonesia menurut jenis, format lama", "BPS, Statistik Keuangan Pemerintah Daerah (tabel 127)", satuan="Ribu Rupiah", **NAS, rinc=["vervar"], ganda=True, catatan="Agregat nasional, 2006-2021. Belanja Pegawai muncul dua kali di sumber; dibedakan (belanja tidak langsung) / (belanja langsung) menurut urutan baris.")
add("apbd_kabkota_agregat", 2186, "Realisasi penerimaan pemerintah kab/kota menurut jenis, rincian 2022", "BPS (tabel 2186)", satuan="Rupiah", **NAS, rinc=["vervar"], catatan="Format akun baru (Permendagri 77/2020); tidak sebanding langsung dengan 787. 2021-2023.")
add("apbd_kabkota_agregat", 2185, "Realisasi pengeluaran pemerintah kab/kota menurut jenis, rincian 2022", "BPS (tabel 2185)", satuan="Rupiah", **NAS, rinc=["vervar"], catatan="Format akun baru; 2021-2023.")
add("apbd_provinsi_agregat", 507, "Realisasi penerimaan pemerintah provinsi seluruh Indonesia menurut jenis, format lama", "BPS (tabel 507)", satuan="Ribu Rupiah", **NAS, rinc=["vervar"], catatan="Agregat seluruh provinsi, 2005-2021.")
add("apbd_provinsi_agregat", 126, "Realisasi pengeluaran pemerintah provinsi seluruh Indonesia menurut jenis, format lama", "BPS (tabel 126)", satuan="Ribu Rupiah", **NAS, rinc=["vervar"], ganda=True, catatan="Agregat, 2005-2021. Belanja Pegawai dua kali, dibedakan menurut urutan (tidak langsung/langsung).")
add("apbd_provinsi_agregat", 2180, "Realisasi penerimaan pemerintah provinsi menurut jenis, rincian 2022", "BPS (tabel 2180)", satuan="Rupiah", **NAS, rinc=["vervar"], catatan="Format akun baru, 2021-2024.")
add("apbd_provinsi_agregat", 2184, "Realisasi pengeluaran pemerintah provinsi menurut jenis, rincian 2022", "BPS (tabel 2184)", satuan="Rupiah", **NAS, rinc=["vervar"], catatan="Format akun baru, 2021-2024.")

KODES = list(dict.fromkeys(c["kode"] for c in D))
NONBPS = ["gfw_tutupan_pohon_kabkota", "gfw_tutupan_pohon_provinsi", "apbd_djpk_pemda"]
RENT = {299: (0, 3000), 297: (0, 250), 971: (0, 90000), 598: (0, 100), 599: (0, 100), 2159: (0, 100), 2160: (0, 100), 635: (0, 5)}


# ---------------------------------------------------------------- normalisasi nama wilayah
def nk(s):
    s = s.lower().replace("kep.", "kepulauan ").replace("d.i.", "di ").replace("dki ", "dki ")
    s = re.sub(r"\b(kabupaten|kab\.?|provinsi|prov\.?)\b", " ", s)
    return re.sub(r"[^a-z0-9]", "", s)

def prov_bps():
    """nama provinsi (dinormalkan) -> kode BPS 4 digit, dari data/penduduk_provinsi.csv."""
    m = {}
    for r in B.baca("penduduk_provinsi"):
        if r["tingkat"] == "provinsi": m[nk(r["wilayah"])] = (r["kode_wilayah"], r["wilayah"])
    m["metrojaya"] = m["dkijakarta"]; m["jakartaraya"] = m["dkijakarta"]; m["yogyakarta"] = m["diyogyakarta"]
    m["bangkabelitung"] = m["kepulauanbangkabelitung"]
    return m

def kabkota_bps():
    """{kode: nama} kab/kota BPS (penduduk_kabkota.csv)."""
    return {r["kode_wilayah"]: r["wilayah"] for r in B.baca("penduduk_kabkota") if r["tingkat"] == "kabkota"}

def fix_kode(rows):
    pm = prov_bps(); out = []; gagal = set()
    for r in rows:
        n = nk(r[1])
        if r[1].strip().upper() in ("INDONESIA", "JUMLAH"): r[0], r[1], r[2] = "9999", "INDONESIA", "nasional"
        elif n in pm: r[0], r[2] = pm[n][0], "provinsi"
        else: gagal.add(r[1]); continue
        out.append(r)
    if gagal: print("  nama tidak terpetakan:", sorted(gagal))
    return out


# ---------------------------------------------------------------- BPS
def tulis_fragmen(baru, diganti):
    os.makedirs(os.path.dirname(KAT_OUT), exist_ok=True)
    lama = []
    if os.path.exists(KAT_OUT): lama = [r for r in list(csv.reader(open(KAT_OUT, encoding="utf-8")))[1:] if r[0] not in diganti]
    with open(KAT_OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(B.KATCOLS); w.writerows(lama + baru)

def milik_saya(kode):
    p = os.path.join(B.DATA, f"{kode}.csv")
    if not os.path.exists(p): return True
    return os.path.exists(KAT_OUT) and any(r[0] == kode for r in list(csv.reader(open(KAT_OUT, encoding="utf-8")))[1:])

def ambil(pilih):
    B.KEY = B._key()
    if not B.KEY: sys.exit("Set BPS_API_KEY_FILE")
    os.makedirs(B.RAW, exist_ok=True)
    hari = date.today().isoformat(); baru = []; diag_all = {}; diproses = set()
    for kode in KODES:
        if pilih and kode not in pilih: continue
        if not milik_saya(kode): print("LEWATI: data/%s.csv sudah ada dan bukan milik skrip ini" % kode); continue
        rows_k = []; kat_k = []
        for cfg in [c for c in D if c["kode"] == kode]:
            rows, diag = B.ambil_cfg(cfg)
            diag_all[f"{kode}:{cfg['var']}"] = diag
            if rows is None: print("GAGAL", kode, cfg["var"]); continue
            if cfg.get("kodefix"): rows = fix_kode(rows)
            if cfg.get("ganda"):  # label sama dua kali: urutan baris = urutan vervar sumber
                sudah = defaultdict(int)
                for r in rows:
                    sudah[(r[3], r[4])] += 1
                    if r[3].strip() == "Belanja Pegawai": r[3] = "Belanja Pegawai (belanja " + ("tidak langsung)" if sudah[(r[3], r[4])] == 1 else "langsung)")
            ths = sorted({r[4] for r in rows})
            catat = [cfg.get("catatan", "")]
            if diag["kosong"]: catat.append("Tahun terdaftar tanpa data: " + ",".join(diag["kosong"]))
            tanpa = sorted(set(diag["tahun_terdaftar"]) - {str(t) for t in ths})
            if tanpa: catat.append("Tahun terdaftar di API tetapi isi kosong (tidak diambil): " + ",".join(tanpa))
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
            baru += kat_k; diproses.add(kode)
    tulis_fragmen(baru, diproses)
    json.dump(diag_all, open("data/raw/tujuan13_17_diag.json", "w"), ensure_ascii=False)
    if B.GAGAL: print("Permintaan gagal:", [g[0] for g in B.GAGAL])


# ---------------------------------------------------------------- DJPK (APBD per pemda)
DJ = "https://djpk.kemenkeu.go.id/portal/"
DJ_TAHUN = tuple(range(2019, 2026))  # ~550 permintaan per tahun; portal menyediakan 2011-2027
DJ_UA = "Mozilla/5.0 (compatible; python-urllib)"

def dj_get(url, f):
    if os.path.exists(f) and os.path.getsize(f) > 0: return open(f, encoding="utf-8").read()
    for i in range(5):
        time.sleep(1.0 + i)
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": DJ_UA}), timeout=60).read().decode("utf-8")
            if "csv_apbd" in url and body.count("<Row>") <= 1: raise ValueError("kosong")  # gangguan sesaat portal: hanya judul kolom
            if body.strip():
                open(f, "w", encoding="utf-8").write(body); return body
        except Exception as e: print("  ulang", type(e).__name__, url[-60:])
    return None

def dj_parse(xml):
    out = {}
    for row in re.findall(r"<Row>(.*?)</Row>", xml, re.S)[1:]:
        c = re.findall(r"<Data[^>]*>(.*?)</Data>", row, re.S)
        if len(c) >= 3:
            akun = re.sub(r"\s+", " ", c[0]).strip()
            if akun == "Belanja Barang Jasa": akun = "Belanja Barang dan Jasa"  # dua ejaan, nilai sama
            if akun == "Belanja Lainnya" and akun in out: akun = "Belanja Lainnya (rincian)"  # 2020: baris pertama = kelompok, kedua = rincian di dalamnya
            v = (float(c[1]), float(c[2]))
            assert out.get(akun, v) == v, ("akun ganda beda nilai", akun)  # baris ganda identik (Belanja Pegawai dst) dibuang
            out[akun] = v
    return out

DJ_ALIAS = {"okutimur": "ogankomeringulutimur", "okuselatan": "ogankomeringuluselatan", "kotapadangsidempuan": "kotapadangsidimpuan", "pontianak": "mempawah",
            "sangihe": "kepulauansangihe", "kepulauansiautagulandangbiaro": "siautagulandangbiaro", "pangkajenekepulauan": "pangkajenedankepulauan",
            "kotamakassar": "kotamakasar", "malukutenggarabarat": "kepulauantanimbar"}

def pemda_bps_kode(pp_nama, kode_prov_bps, nama, kab):
    nama_n = "kota" + nk(nama[5:]) if nama.startswith("Kota ") else nk(nama)
    nama_n = DJ_ALIAS.get(nama_n, nama_n)
    for k, v in kab.items():
        if k[:2] != kode_prov_bps[:2]: continue
        if nama_n in [("kota" + nk(a[5:]) if a.startswith("Kota ") else nk(a)) for a in v.split(" / ")]: return k  # BPS menulis "nama lama / nama baru"
    return None

def djpk():
    d = os.path.join(RAW13, "djpk"); os.makedirs(d, exist_ok=True)
    pm = prov_bps(); kab = kabkota_bps(); hasil = []; tdk = defaultdict(list); n_req = 0
    pemda_list = {}
    for th in DJ_TAHUN:
        for pp in range(1, 39):
            body = dj_get(f"{DJ}pemda/{pp:02d}/{th}", os.path.join(d, f"pemda_{th}_{pp:02d}.json"))
            if body is None: print("GAGAL daftar pemda", th, pp); continue
            pemda_list[(th, pp)] = {k: v for k, v in json.loads(body).items() if k != "--"}
    # petakan nama provinsi DJPK -> kode BPS
    peta = {}
    for (th, pp), L in pemda_list.items():
        nm = L.get("00", ""); n = nk(nm)
        if n in pm: peta[pp] = pm[n][0]
        else: print("provinsi DJPK tak terpetakan", pp, nm)
    for th in DJ_TAHUN:
        for pp in range(1, 39):
            L = pemda_list.get((th, pp));
            if not L or pp not in peta: continue
            for kd, nama in sorted(L.items()):
                f = os.path.join(d, f"apbd_{th}_12_{pp:02d}_{kd}.xml")
                if kd == "00": kode, tk, wil = peta[pp], "provinsi", nama.replace("Provinsi ", "").upper()
                else:
                    kode = pemda_bps_kode(pp, peta[pp], nama, kab); tk, wil = "kabkota", nama
                    if kode is None: tdk[th].append((pp, kd, nama)); continue
                    wil = kab[kode]
                xml = dj_get(f"{DJ}csv_apbd?type=apbd&periode=12&tahun={th}&provinsi={pp:02d}&pemda={kd}", f)
                n_req += 1
                if xml is None: print("GAGAL", th, pp, kd); continue
                for akun, (ang, rea) in dj_parse(xml).items():
                    for lab, v in (("Anggaran", ang), ("Realisasi", rea)):
                        hasil.append([kode, wil, tk, f"{akun} | {lab}", th, "Tahun", format(v, ".2f"), "DJPK SIKD, APBD periode 12 (akhir tahun)", ""])
        print("selesai", th, "baris", len(hasil), "tidak terpetakan", len(tdk[th]), flush=True)
    # data nasional (semua pemda) untuk cek silang
    for th in DJ_TAHUN:
        dj_get(f"{DJ}csv_apbd?type=apbd&periode=12&tahun={th}&provinsi=--&pemda=--", os.path.join(d, f"apbd_{th}_12_nasional.xml"))
    for th, L in tdk.items():
        for x in L: print("tidak terpetakan ke kode BPS", th, x)
    kode = "apbd_djpk_pemda"
    if not milik_saya(kode): sys.exit("data/%s.csv sudah ada, bukan milik skrip ini" % kode)
    hasil.sort(key=lambda r: (r[0], r[3], r[4]))
    with open(os.path.join(B.DATA, kode + ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(B.COLS); w.writerows(hasil)
    ths = sorted({r[4] for r in hasil})
    baris = [kode, "APBD per pemda (provinsi dan kab/kota): anggaran dan realisasi pendapatan, PAD, belanja, pembiayaan (17.1)", "", "Portal Data SIKD, DJPK Kemenkeu - Data APBD (periode 12)", "Rupiah",
             "kabkota+provinsi", ths[0], ths[-1], len(hasil), "DJPK SIKD, APBD periode 12 (akhir tahun)",
             "Sumber non-BPS (var_id kosong): unduhan CSV (sebenarnya XML Excel) dari formulir publik portal; tanpa login; robots.txt tidak ada (404). Lisensi tidak tertulis. Data laporan pemda ke SIKD, belum tentu diaudit. DKI Jakarta: hanya provinsi (kota administrasi tidak punya APBD). 26 kab/kota di Papua Selatan/Tengah/Pegunungan/Barat Daya kosong sebelum 2023 (portal error). Rincian = akun | Anggaran/Realisasi.",
             DJ + "data/apbd?periode=12&tahun={tahun}&provinsi={pp}&pemda={pemda}", date.today().isoformat()]
    tulis_fragmen([baris], {kode}); print("ditulis", kode, len(hasil), "baris;", n_req, "permintaan XML")


# ---------------------------------------------------------------- Global Forest Watch
GFW_F = os.path.join(RAW13, "gfw", "IDN_2025.xlsx")
GFW_F_LAMA = os.path.join(RAW13, "gfw", "IDN.xlsx")  # versi 2021; hanya untuk 5 kab/kota Kaltara yang hilang dari berkas 2025
GFW_URL = "https://gfw2-data.s3.amazonaws.com/country-pages/country_stats/download/2025/IDN.xlsx"
GFW_PROV = {"aceh": "11", "bali": "51", "bangkabelitung": "19", "banten": "36", "bengkulu": "17", "gorontalo": "75", "jakartaraya": "31", "jambi": "15",
            "jawabarat": "32", "jawatengah": "33", "jawatimur": "35", "kalimantanbarat": "61", "kalimantanselatan": "63", "kalimantantengah": "62",
            "kalimantantimur": "64", "kalimantanutara": "65", "kepulauanriau": "21", "lampung": "18", "maluku": "81", "malukuutara": "82", "nusatenggarabarat": "52",
            "nusatenggaratimur": "53", "papua": "94", "papuabarat": "91", "riau": "14", "sulawesibarat": "76", "sulawesiselatan": "73", "sulawesitengah": "72",
            "sulawesitenggara": "74", "sulawesiutara": "71", "sumaterabarat": "13", "sumateraselatan": "16", "sumaterautara": "12", "yogyakarta": "34"}
GFW_ANAK = {"94": ("94", "95", "96", "97"), "91": ("91", "92"), "64": ("64", "65")}  # induk pra-pemekaran -> kode provinsi BPS sekarang
GFW_ALIAS = {"tanjungjabungb": "tanjungjabungbarat", "tanjungjabungt": "tanjungjabungtimur", "malukutenggarabarat": "kepulauantanimbar", "mamujuutara": "pasangkayu",
             "makassar": "kotamakasar", "pakpakbarat": "pakpakbharat", "tobasamosir": "toba", "tarakan": "kotatarakan", "pontianak": "mempawah"}
GFW_AIR = ("danau", "waduk", "lake")  # badan air GADM, bukan wilayah administrasi
GFW_SERI = "GFW/UMD tree cover loss (data 2001-2025, unduhan 2026-04-28), ambang tutupan 30%"
GFW_SERI_LAMA = "GFW/UMD Hansen v1.8 (data 2001-2020), ambang tutupan 30%"

def gfw_baris(r, kode, wil, tk, akhir=2025, seri=GFW_SERI):
    hdr = r[0]; v = r[1]; out = []
    g = lambda c: v[hdr.index(c)]
    for rinc, th, c in [("Luas wilayah (ha)", 2000, "area_ha"), ("Luas tutupan pohon 2000 (ha)", 2000, "extent_2000_ha"),
                        ("Luas tutupan pohon 2010 (ha)", 2010, "extent_2010_ha")] + \
                       [("Kehilangan tutupan pohon (ha)", y, f"tc_loss_ha_{y}") for y in range(2001, akhir + 1)]:
        if g(c) is not None: out.append([kode, wil, tk, rinc, th, "Tahun", str(g(c)), seri, ""])
    return out

def gfw():
    import openpyxl
    if not os.path.exists(GFW_F):
        os.makedirs(os.path.dirname(GFW_F), exist_ok=True)
        urllib.request.urlretrieve(GFW_URL, GFW_F)
    wb = openpyxl.load_workbook(GFW_F, read_only=True); wb_lama = openpyxl.load_workbook(GFW_F_LAMA, read_only=True)
    pm = prov_bps(); kab = kabkota_bps()
    def sheet(n, wb=wb):
        rows = list(wb[n].iter_rows(values_only=True)); hdr = list(rows[0]); i = hdr.index("threshold")
        return [(hdr, x) for x in rows[1:] if x[i] == 30]
    s1 = sheet("Subnational 1 tree cover loss"); s2 = sheet("Subnational 2 tree cover loss")
    p_out = []; pk = {}
    for hdr, x in s1:
        n = nk(x[1]); k = GFW_PROV[n]; pk[n] = k
        # induk Papua pra-pemekaran: kode induk BPS saat ini (Papua 9400, Papua Barat 9100)
        p_out += gfw_baris((hdr, x), k + "00", x[1].upper(), "provinsi")
    k_out = []; tdk = []
    for hdr, x in s2:
        pn = nk(x[1]); cand = GFW_ANAK.get(GFW_PROV[pn], (GFW_PROV[pn],)); nama = x[2]
        pref = "kota" + nk(nama[5:]) if nama.startswith("Kota ") else nk(nama)
        pref = GFW_ALIAS.get(pref, pref)
        if nama.lower().startswith(GFW_AIR): tdk.append((x[1], nama, "badan air, dibuang")); continue
        hit = []
        def alt(nm): return [("kota" + nk(a[5:]) if a.startswith("Kota ") else nk(a)) for a in nm.split(" / ")]  # BPS menulis "nama lama / nama baru"
        for kd, nm in kab.items():
            if kd[:2] not in cand: continue
            if any(vn == pref or ("kota" + vn) == pref or vn == "kota" + pref for vn in alt(nm)): hit.append(kd)
        exact = [h for h in hit if pref in alt(kab[h])]
        hit = exact or hit
        if len(hit) > 1 and GFW_PROV[pn] in GFW_ANAK: hit = [h for h in hit if h[:2] != GFW_PROV[pn]] or hit  # kode baru (provinsi pemekaran) bila ada dua
        if len(hit) == 1: k_out += gfw_baris((hdr, x), hit[0], kab[hit[0]], "kabkota")
        else: tdk.append((x[1], nama, hit)); k_out += gfw_baris((hdr, x), "", f"{nama} ({x[1]})", "kabkota")
    # Lima kab/kota Kaltara tidak ada di berkas 2025: pakai versi lama (sampai 2020), asal jumlahnya = provinsi Kaltara di berkas baru.
    n_lama = 0
    for hdr, x in sheet("Subnational 2 tree cover loss", wb_lama):
        n = nk(x[2]); kd = [k for k, nm in kab.items() if k[:2] == "65" and nk(nm) == GFW_ALIAS.get(n, n)]
        if x[1] == "Kalimantan Timur" and kd: k_out += gfw_baris((hdr, x), kd[0], kab[kd[0]], "kabkota", 2020, GFW_SERI_LAMA); n_lama += 1
    assert n_lama == 5, n_lama
    for y in range(2001, 2021):
        a = sum(float(r[6]) for r in k_out if r[0][:2] == "65" and r[4] == y and r[3].startswith("Kehilangan"))
        b = next(float(r[6]) for r in p_out if r[0] == "6500" and r[4] == y and r[3].startswith("Kehilangan"))
        assert abs(a - b) <= 0.001 * b, ("Kaltara: jumlah kab lama != provinsi baru", y, a, b)
    kk = [r[0] for r in k_out if r[3] == "Luas wilayah (ha)" and r[0]]
    assert len(kk) == len(set(kk)), "dua unit GFW dipetakan ke kode BPS yang sama: " + str([k for k in set(kk) if kk.count(k) > 1])
    print("kab/kota GFW:", len(s2), "terpetakan:", len(s2) - len(tdk), "tak terpetakan:", len(tdk))
    for t in tdk: print("  tak terpetakan", t)
    baru = []; hari = date.today().isoformat()
    for kode, rows, tk, nama in (("gfw_tutupan_pohon_kabkota", k_out, "kabkota", "Tutupan dan kehilangan tutupan pohon 2001-2025 menurut kab/kota (ambang tutupan 30%) (15.1, 15.2)"),
                                 ("gfw_tutupan_pohon_provinsi", p_out, "provinsi", "Tutupan dan kehilangan tutupan pohon 2001-2025 menurut provinsi (ambang tutupan 30%) (15.1, 15.2)")):
        if not milik_saya(kode): print("LEWATI", kode); continue
        rows.sort(key=lambda r: (r[0], r[1], r[3], r[4]))
        with open(os.path.join(B.DATA, kode + ".csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(B.COLS); w.writerows(rows)
        ths = sorted({r[4] for r in rows})
        cat = ("Sumber non-BPS (var_id kosong): Global Forest Watch / UMD GLAD (Hansen dkk. 2013) dan WRI, berkas unduhan negara IDN.xlsx (2025) dari halaman Global Nature Watch (nama baru GFW), tanpa login. Lisensi CC BY 4.0 (metadata API data-api.globalforestwatch.org). "
               "Kehilangan tutupan pohon bukan deforestasi (termasuk hutan tanaman, panen, kebakaran). Metode deteksi berubah 2011-2015: tampilkan mulai 2011, jangan bandingkan langsung dengan 2001-2010. Batas wilayah GADM 4.1 (Papua dan Papua Barat sebelum pemekaran; kode diberi kode induk). "
               "Hanya ambang tutupan 30%. " + ("Nama GADM dipetakan ke kode BPS lewat nama; yang tidak cocok (waduk dsb) berkode kosong. Lima kab/kota Kalimantan Utara tidak ada di berkas 2025: memakai versi 2021, hanya sampai 2020 (kolom seri berbeda). " if tk == "kabkota" else ""))
        baru.append([kode, nama, "", "Global Forest Watch - UMD tree cover loss (IDN.xlsx)", "Hektar", tk, ths[0], ths[-1], len(rows), GFW_SERI, cat, GFW_URL, hari])
        print("ditulis", kode, len(rows))
    tulis_fragmen(baru, {b[0] for b in baru})


# ---------------------------------------------------------------- cek
def cfg_of(kode, var):
    return next((c for c in D if c["kode"] == kode and c["var"] == int(var)), {})

def un(kd, th, kunci=""):
    f = os.path.join(B.DATA, "sdg_nasional_un.csv")
    return [(r["rincian"][:50], r["nilai"]) for r in csv.DictReader(open(f, encoding="utf-8")) if r["seri_kode"] == kd and r["tahun"] == str(th) and kunci in r["rincian"]]

def nas(kode, var, th, rinc=None):
    return [(r["rincian"], float(r["nilai"])) for r in B.baca(kode) if r["var_id"] == str(var) and r["tahun"] == str(th) and r["tingkat"] == "nasional" and (rinc is None or r["rincian"] == rinc)]

def cek():
    print("== 1. duplikat, angka, rentang")
    tot = 0; semua = [k for k in KODES + NONBPS if os.path.exists(os.path.join(B.DATA, k + '.csv'))]
    for kode in semua:
        R = B.baca(kode); tot += len(R)
        ks = [(r["kode_wilayah"], r["wilayah"], r["rincian"], r["tahun"], r["periode"], r["seri"], r["var_id"]) for r in R]
        assert len(ks) == len(set(ks)), f"duplikat di {kode}"
        nol = defaultdict(int); neg = defaultdict(int); kosong_kode = 0
        for r in R:
            x = float(r["nilai"]); c = cfg_of(kode, r["var_id"]) if r["var_id"] else {}
            if c.get("persen"): assert 0 <= x <= 100, (kode, r)
            elif r["var_id"] and int(r["var_id"]) in RENT: assert RENT[int(r["var_id"])][0] <= x <= RENT[int(r["var_id"])][1], (kode, r)
            elif kode == "apbd_djpk_pemda" and x < 0: neg[r["rincian"]] += 1  # pembiayaan neto/penerimaan pembiayaan bisa negatif; dilaporkan, tidak dikoreksi
            elif kode not in ("emisi_grk_sektor_nasional", "apbd_djpk_pemda"): assert x >= 0, (kode, r)
            if x == 0: nol[r["var_id"] or r["rincian"][:25]] += 1
            if not r["kode_wilayah"]: kosong_kode += 1
        print(f"OK {kode}: {len(R)} baris" + (f"; nilai 0 (tidak dikoreksi): {dict(nol)}" if nol else "") + (f"; kode kosong: {kosong_kode}" if kosong_kode else "") + (f"; nilai negatif per rincian: {dict(neg)}" if neg else ""))
    print(f"total {tot} baris di {len(semua)} berkas; tanpa duplikat, semua numerik, persen 0-100, tidak negatif kecuali pembiayaan DJPK (dilaporkan)")
    print("== 2. jumlah wilayah per tahun (tahun:jumlah)")
    for kode in semua:
        per = defaultdict(lambda: defaultdict(set))
        for r in B.baca(kode): per[(r["var_id"], r["tingkat"])][int(r["tahun"])].add(r["kode_wilayah"])
        for (v, tk), by in sorted(per.items()):
            if tk != "nasional": print(f"{kode} var{v or '-'} {tk}: ", " ".join(f"{y}:{len(s)}" for y, s in sorted(by.items())))
    print("== 3. konsistensi internal")
    # 3a perikanan tangkap: laut + umum = tangkap; jumlah provinsi = INDONESIA; banding tabel 1128 (ribu ton)
    T = {(r["var_id"], r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("perikanan_tangkap_provinsi")}
    for v in ("1054", "1055"):
        for th in sorted({k[2] for k in T}):
            ps = sum(x for k, x in T.items() if k[0] == v and k[2] == th and k[1] != "9999")
            assert abs(ps - T[(v, "9999", th)]) <= 0.001 * T[(v, "9999", th)] + 1, (v, th, ps, T[(v, "9999", th)])
    print("OK perikanan tangkap: jumlah provinsi = INDONESIA (toleransi 0,1%) var 1054, 1055")
    print("   2018: tangkap laut+umum nasional (ribu ton)", round((T[("1054", "9999", "2018")] + T[("1055", "9999", "2018")]) / 1000, 1), "| tabel 1128 2018:", [(a, b) for a, b in nas("perikanan_nasional", 1128, 2018)][:14])
    # 3b budidaya
    Bd = [r for r in B.baca("perikanan_budidaya_provinsi") if r["var_id"] == "1509" and r["tahun"] == "2023"]
    print("   budidaya 2023 INDONESIA per jenis (ton):", {r["rincian"]: float(r["nilai"]) for r in Bd if r["kode_wilayah"] == "9999"})
    # 3c tutupan lahan
    L = defaultdict(float)
    for r in B.baca("tutupan_lahan_provinsi"): L[(r["kode_wilayah"], r["tahun"], r["rincian"])] = float(r["nilai"])
    bad = 0; selisih = []
    for (k, th, rc), x in L.items():
        if rc == "Jumlah":
            a = sum(v for (k2, t2, r2), v in L.items() if k2 == k and t2 == th and r2 != "Jumlah")
            selisih.append(abs(a - x) / max(x, 1))
    print(f"tutupan lahan: dalam + luar kawasan hutan vs Jumlah: {len(selisih)} pasangan, {sum(1 for x in selisih if x > 0.01)} selisih > 1% (DI Yogyakarta 2016: Jumlah 3194 vs komponen 319,4), median {sorted(selisih)[len(selisih)//2]:.5f}")
    # 3d akta: 2014 vs 1831
    A = {(r["var_id"], r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("akta_kelahiran_provinsi")}
    dif = [abs(A[("2014", k, t)] - x) for (v, k, t), x in A.items() if v == "1831" and ("2014", k, t) in A]
    print(f"akta: var 2014 vs var 1831 pada tahun/provinsi sama: {len(dif)} pasangan, selisih maks {max(dif):.2f}, median {sorted(dif)[len(dif)//2]:.2f} poin")
    # 3e tindak pidana: jumlah Polda = INDONESIA; risiko = jumlah/penduduk
    K = {(r["var_id"], r["kode_wilayah"], r["tahun"]): float(r["nilai"]) for r in B.baca("tindak_pidana_polda")}
    bd = [th for th in sorted({k[2] for k in K if k[0] == "101"}) if abs(sum(x for k, x in K.items() if k[0] == "101" and k[2] == th and k[1] != "9999") - K[("101", "9999", th)]) > 0.5]
    print("OK tindak pidana: jumlah Polda = baris INDONESIA di semua tahun 2000-2025" if not bd else f"tindak pidana: jumlah Polda != INDONESIA di {bd}")
    pn = {r["tahun"]: float(r["nilai"]) * 1000 for r in B.baca("penduduk_nasional")}  # ribu jiwa -> jiwa
    for th in ("2019", "2023"):
        print(f"   risiko nasional {th}: tabel 299 = {K.get(('299', '9999', th))} per 100.000 | jumlah kasus / penduduk_nasional x 100.000 = {K[('101', '9999', th)] / pn[th] * 1e5:.1f}")
    # 3f APBD agregat: JUMLAH = pendapatan + pembiayaan?
    for kode, pend, th in (("apbd_kabkota_agregat", "787", "2021"), ("apbd_kabkota_agregat", "2186", "2023"), ("apbd_provinsi_agregat", "507", "2021"), ("apbd_provinsi_agregat", "2180", "2023")):
        v = {(r["var_id"], r["rincian"], r["tahun"]): float(r["nilai"]) for r in B.baca(kode)}
        g = lambda t: [x for (a, b, c), x in v.items() if a == pend and c == th and t in b]
        pd_, pb, jm, pad = g("PENDAPATAN DAERAH") or g("A. PENDAPATAN DAERAH"), g("PEMBIAYAAN DAERAH"), g("JUMLAH"), g("Pendapatan Asli Daerah")
        print(f"   {kode} {pend} {th}: pendapatan {pd_} pembiayaan {pb} jumlah {jm} PAD {pad}; PAD <= pendapatan: {all(a <= b for a, b in zip(pad, pd_))}")
    print("== 4. GFW: jumlah kab/kota = provinsi; nasional")
    Kp = defaultdict(float); Pp = {}
    for r in B.baca("gfw_tutupan_pohon_kabkota"):
        if r["rincian"] == "Kehilangan tutupan pohon (ha)": Kp[(r["kode_wilayah"][:2], r["tahun"])] += float(r["nilai"])
    for r in B.baca("gfw_tutupan_pohon_provinsi"):
        if r["rincian"] == "Kehilangan tutupan pohon (ha)": Pp[(r["kode_wilayah"][:2], r["tahun"])] = float(r["nilai"])
    ds = defaultdict(float)
    for (k, th), x in Pp.items(): ds[th] += x
    tot_k = defaultdict(float)
    for (k, th), x in Kp.items(): tot_k[th] += x
    rel = [abs(tot_k[t] - ds[t]) / ds[t] for t in ds]
    print(f"   kehilangan tutupan nasional: jumlah kab/kota (terpetakan) vs jumlah provinsi per tahun: selisih relatif maks {max(rel):.4f}; 2020 provinsi {ds['2020']:.0f} ha, 2016 {ds['2016']:.0f} ha, 2001 {ds['2001']:.0f} ha")
    print("   (jumlah per provinsi induk Papua dll: pemetaan kode dua digit induk menyatukan pemekaran; selisih kecil = badan air dibuang)")
    print("== 5. banding nasional dengan UN / angka resmi")
    print("Internet penduduk 5+ (BPS 406 INDONESIA, perkotaan+perdesaan):", {t: nas("akses_tik_provinsi", 406, t, "Perkotaan+Perdesaan") for t in (2020, 2023)}, "| UN IT_USE_ii99 2020/2023:", un("IT_USE_ii99", 2020), un("IT_USE_ii99", 2023))
    print("Akta 0-4 (BPS 1827 nasional) 2017-2023:", {t: nas("akta_kelahiran_provinsi", 1827, t) for t in (2017, 2023)}, "| UN SG_REG_BRTH:", [(r, v) for r in range(2010, 2025) for v in un("SG_REG_BRTH", r)])
    print("Korban kekerasan 12 bulan (BPS 1311 nasional) 2019/2022:", {t: nas("korban_kejahatan_provinsi", 1311, t) for t in (2019, 2022, 2024)}, "| UN VC_VOV_PHY_ASLT 2019/2022:", un("VC_VOV_PHY_ASLT", 2019), un("VC_VOV_PHY_ASLT", 2022))
    print("Lapor polisi (BPS 2740 nasional):", {t: nas("korban_kejahatan_provinsi", 2740, t) for t in (2020, 2024)}, "| UN VC_PRR_PHY_VIO 2020/2024:", un("VC_PRR_PHY_VIO", 2020), un("VC_PRR_PHY_VIO", 2024))
    print("Hutan: kawasan hutan nasional BPS 1304 (ribu ha) 2023:", nas("tutupan_lahan_provinsi", 1304, 2023), "| UN AG_LND_FRST (% luas daratan) 2020/2022:", un("AG_LND_FRST", 2020), un("AG_LND_FRST", 2022), "| UN AG_LND_TOTL (ribu ha):", un("AG_LND_TOTL", 2020))
    print("Konservasi perairan (BPS 1289/1805):", [(r["rincian"], r["tahun"], r["nilai"]) for r in B.baca("konservasi_perairan_nasional") if r["tahun"] in ("2016", "2020") and r["tingkat"] == "nasional"], "| UN ER_MRN_MPA 2016/2020:", un("ER_MRN_MPA", 2016), un("ER_MRN_MPA", 2020))
    print("IPAK nasional (BPS 635):", [(r["rincian"], r["tahun"], r["nilai"]) for r in B.baca("ipak_nasional") if r["tahun"] in ("2023", "2024")])
    print("IDI nasional metode baru (2161):", [(r["rincian"], r["tahun"], r["nilai"]) for r in B.baca("idi_metode_baru_provinsi") if r["var_id"] == "2161" and r["tahun"] in ("2023", "2024", "2025")])
    print("Emisi GRK sektor (2287) total 2022 (ribu ton CO2):", [(r["rincian"], r["nilai"]) for r in B.baca("emisi_grk_sektor_nasional") if r["tahun"] == "2022" and r["rincian"].startswith("TOTAL EMISI | ")], "| UN EN_ATM_GHGT_WOLU 2022 (Mt CO2e, tanpa LULUCF):", un("EN_ATM_GHGT_WOLU", 2022), "| WLU:", un("EN_ATM_GHGT_WLU", 2022))
    if os.path.exists(os.path.join(B.DATA, 'apbd_djpk_pemda.csv')): dj_cek()


def dj_cek():
    print("== 6. APBD DJPK per pemda")
    R = B.baca("apbd_djpk_pemda"); d = os.path.join(RAW13, "djpk")
    for th in sorted({r["tahun"] for r in R}):
        pend = defaultdict(float)
        for r in R:
            if r["tahun"] == th and r["rincian"] == "Pendapatan Daerah | Realisasi": pend[r["tingkat"]] += float(r["nilai"])
        n = len({r["kode_wilayah"] for r in R if r["tahun"] == th and r["tingkat"] == "kabkota"}); npv = len({r["kode_wilayah"] for r in R if r["tahun"] == th and r["tingkat"] == "provinsi"})
        xml = open(os.path.join(d, f"apbd_{th}_12_nasional.xml"), encoding="utf-8").read(); nas_ = dj_parse(xml)["Pendapatan Daerah"][1]
        print(f"   {th}: {n} kab/kota + {npv} provinsi; jumlah realisasi pendapatan: kab/kota {pend['kabkota']:.4g} + provinsi {pend['provinsi']:.4g} = {pend['kabkota'] + pend['provinsi']:.4g}; baris nasional portal (semua pemda) {nas_:.4g}; selisih {100 * (pend['kabkota'] + pend['provinsi'] - nas_) / nas_:.2f}%")
    xml = open(os.path.join(d, "apbd_2023_12_nasional.xml"), encoding="utf-8").read(); n23 = dj_parse(xml)
    kk = {(r["var_id"], r["rincian"], r["tahun"]): float(r["nilai"]) for r in B.baca("apbd_kabkota_agregat")}; pv = {(r["var_id"], r["rincian"], r["tahun"]): float(r["nilai"]) for r in B.baca("apbd_provinsi_agregat")}
    bp = lambda d, v, kunci: sum(x for (a_, b_, c_), x in d.items() if a_ == v and c_ == "2023" and b_.upper().endswith(kunci))
    pend_b = bp(kk, "2186", "PENDAPATAN DAERAH") + bp(pv, "2180", "PENDAPATAN DAERAH"); pad_b = bp(kk, "2186", "PENDAPATAN ASLI DAERAH") + bp(pv, "2180", "PENDAPATAN ASLI DAERAH")
    pd_, pa_ = n23["Pendapatan Daerah"], n23["PAD"]  # (anggaran, realisasi)
    print(f"   2023 BPS (2186 kab/kota + 2180 provinsi, berjudul 'realisasi'): pendapatan {pend_b:.4g}, PAD {pad_b:.4g} | DJPK semua pemda: pendapatan anggaran {pd_[0]:.4g}, realisasi {pd_[1]:.4g}; PAD anggaran {pa_[0]:.4g}, realisasi {pa_[1]:.4g}")
    print(f"   selisih BPS vs DJPK realisasi: pendapatan {100 * (pend_b / pd_[1] - 1):+.1f}%, PAD {100 * (pad_b / pa_[1] - 1):+.1f}% | vs DJPK anggaran: pendapatan {100 * (pend_b / pd_[0] - 1):+.1f}%, PAD {100 * (pad_b / pa_[0] - 1):+.1f}%")


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "ambil": ambil(sys.argv[2:])
    else: {"djpk": djpk, "gfw": gfw, "cek": cek}[a]()
