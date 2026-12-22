"""Bangun database percobaan (SDG tujuan 1 dan 2) dari CSV di data/.

python3 bangun_db.py   -> data/percobaan.db + data/contoh_unduhan.csv
Database lama hanya diganti kalau semua pemeriksaan lolos.
"""
import csv, os, sqlite3

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
HASIL = os.path.join(DATA, "percobaan.db")

SKEMA = """
CREATE TABLE sumber (id INTEGER PRIMARY KEY, nama TEXT NOT NULL UNIQUE, url TEXT NOT NULL) STRICT;
CREATE TABLE indikator (
  id INTEGER PRIMARY KEY, kode TEXT NOT NULL UNIQUE, nama TEXT NOT NULL,
  arah TEXT CHECK (arah IN ('naik_baik','turun_baik')),          -- NULL = netral
  tampil INTEGER NOT NULL CHECK (tampil IN (0,1))) STRICT;
CREATE TABLE indikator_tujuan (
  indikator_id INTEGER NOT NULL REFERENCES indikator, tujuan INTEGER NOT NULL CHECK (tujuan BETWEEN 1 AND 17),
  nomor TEXT,                                                    -- nomor indikator UN
  hubungan TEXT NOT NULL CHECK (hubungan IN ('resmi','mendekati','pendukung')),
  utama INTEGER NOT NULL CHECK (utama IN (0,1)),
  PRIMARY KEY (indikator_id, tujuan)) STRICT, WITHOUT ROWID;
CREATE TABLE seri (
  id INTEGER PRIMARY KEY, indikator_id INTEGER NOT NULL REFERENCES indikator,
  sumber_id INTEGER NOT NULL REFERENCES sumber, kode_asal TEXT NOT NULL, nama TEXT NOT NULL,
  satuan TEXT NOT NULL, asal TEXT NOT NULL, urutan INTEGER NOT NULL, catatan TEXT, diambil TEXT,
  UNIQUE (indikator_id, sumber_id, kode_asal, asal)) STRICT;
CREATE TABLE wilayah (
  kode TEXT PRIMARY KEY, nama TEXT NOT NULL, tingkat TEXT NOT NULL CHECK (tingkat IN ('nasional','provinsi','kabkota')),
  induk TEXT REFERENCES wilayah, catatan TEXT) STRICT, WITHOUT ROWID;
CREATE TABLE wilayah_kode_lama (kode_lama TEXT PRIMARY KEY, kode TEXT NOT NULL REFERENCES wilayah) STRICT, WITHOUT ROWID;
CREATE TABLE rincian (
  id INTEGER PRIMARY KEY, daerah TEXT NOT NULL, jenis_kelamin TEXT NOT NULL, umur TEXT NOT NULL, kuintil TEXT NOT NULL,
  kategori TEXT NOT NULL,                                        -- mis. subsektor petani, jenis produk
  UNIQUE (daerah, jenis_kelamin, umur, kuintil, kategori)) STRICT;
CREATE TABLE nilai (
  seri_id INTEGER NOT NULL REFERENCES seri, wilayah TEXT NOT NULL REFERENCES wilayah,
  rincian_id INTEGER NOT NULL REFERENCES rincian, tahun INTEGER NOT NULL CHECK (tahun BETWEEN 1900 AND 2100),
  periode TEXT NOT NULL CHECK (periode IN ('TH','S1','S2') OR periode BETWEEN 'B01' AND 'B12'),
  bulan INTEGER CHECK (bulan BETWEEN 1 AND 12),                  -- bulan survei; NULL = tidak diketahui
  nilai REAL NOT NULL,
  sifat TEXT,                                                    -- kode UN: C/CA data negara, E estimasi, M model, G pemantauan global
  status TEXT NOT NULL DEFAULT 'ok' CHECK (status IN ('ok','janggal')), catatan TEXT,
  PRIMARY KEY (seri_id, wilayah, rincian_id, tahun, periode),
  CHECK (status = 'ok' OR catatan IS NOT NULL)) STRICT, WITHOUT ROWID;
CREATE INDEX nilai_peta ON nilai (seri_id, tahun, periode, rincian_id);
CREATE TABLE bawaan (                                            -- seri yang tampil pertama di tiap tingkat
  indikator_id INTEGER NOT NULL REFERENCES indikator, tingkat TEXT NOT NULL,
  seri_id INTEGER NOT NULL REFERENCES seri, PRIMARY KEY (indikator_id, tingkat)) STRICT, WITHOUT ROWID;
CREATE VIEW unduhan AS
  SELECT i.kode AS indikator, i.nama AS nama_indikator, w.kode AS kode_wilayah, w.nama AS wilayah, w.tingkat, p.nama AS provinsi,
    r.daerah, r.jenis_kelamin, r.umur, r.kuintil, r.kategori, n.tahun, n.periode, n.bulan, n.nilai, s.satuan, s.nama AS seri,
    u.nama AS sumber, s.asal, n.status, n.catatan
  FROM nilai n JOIN seri s ON s.id = n.seri_id JOIN indikator i ON i.id = s.indikator_id JOIN sumber u ON u.id = s.sumber_id
  JOIN wilayah w ON w.kode = n.wilayah LEFT JOIN wilayah p ON p.kode = w.induk AND p.tingkat = 'provinsi'
  JOIN rincian r ON r.id = n.rincian_id;
"""

# kode, nama, arah, tampil, [(tujuan, nomor, hubungan, utama)], file BPS (urut dari yang diutamakan), nomor/seri UN
# "berkas:Rincian (satuan)" = ambil satu rincian saja; satuannya dari teks dalam kurung kalau ada.
INDIKATOR = [
    ("persen_miskin", "Persentase penduduk miskin", "turun_baik", 1, [(1, "1.2.1", "resmi", 1)],
     ["miskin_persen_provinsi", "miskin_persen_kabkota"], ["1.2.1"]),
    ("jumlah_miskin", "Jumlah penduduk miskin", "turun_baik", 1, [(1, None, "pendukung", 1)],
     ["miskin_jumlah_provinsi", "miskin_jumlah_kabkota"], []),
    ("garis_kemiskinan", "Garis kemiskinan", None, 1, [(1, None, "pendukung", 1)],
     ["garis_kemiskinan_kabkota", "garis_kemiskinan_provinsi"], []),
    ("kedalaman_miskin", "Kedalaman kemiskinan (P1)", "turun_baik", 1, [(1, None, "pendukung", 1)],
     ["miskin_p1_provinsi", "miskin_p1_kabkota"], []),
    ("keparahan_miskin", "Keparahan kemiskinan (P2)", "turun_baik", 1, [(1, None, "pendukung", 1)],
     ["miskin_p2_provinsi", "miskin_p2_kabkota"], []),
    ("air_minum", "Akses air minum", "naik_baik", 1, [(6, "6.1.1", "mendekati", 1), (1, "1.4.1", "resmi", 0)],
     ["air_minum_provinsi", "air_minum_kabkota"], ["SP_ACS_BSRVH2O"]),
    ("sanitasi", "Akses sanitasi", "naik_baik", 1, [(6, "6.2.1", "mendekati", 1), (1, "1.4.1", "resmi", 0)],
     ["sanitasi_provinsi", "sanitasi_kabkota"], ["SP_ACS_BSRVSAN"]),
    ("listrik", "Akses listrik", "naik_baik", 1, [(7, "7.1.1", "mendekati", 1), (1, "1.4.1", "mendekati", 0)],
     ["listrik_provinsi", "listrik_kabkota"], []),
    ("jkn", "Peserta Jaminan Kesehatan Nasional", "naik_baik", 1, [(1, "1.3.1", "mendekati", 1), (3, "3.8.1", "pendukung", 0)], ["jkn_provinsi"], []),
    ("rumah_sertifikat", "Rumah milik sendiri bersertifikat", "naik_baik", 1, [(1, "1.4.2", "mendekati", 1)],
     ["rumah_sertifikat_provinsi"], []),
    ("miskin_internasional", "Kemiskinan garis internasional", "turun_baik", 1, [(1, "1.1.1", "resmi", 1)], [], ["1.1.1"]),
    ("perlindungan_sosial", "Cakupan perlindungan sosial", "naik_baik", 1, [(1, "1.3.1", "resmi", 1)], [], ["1.3.1"]),
    ("korban_bencana", "Korban bencana", "turun_baik", 1,
     [(1, "1.5.1", "resmi", 1), (11, "11.5.1", "resmi", 0), (13, "13.1.1", "resmi", 0)], [], ["1.5.1"]),
    ("kerugian_bencana", "Kerugian ekonomi akibat bencana", "turun_baik", 1, [(1, "1.5.2", "resmi", 1)], [], ["1.5.2"]),
    ("hibah_kemiskinan", "Hibah pengentasan kemiskinan", None, 1, [(1, "1.a.1", "resmi", 1)], [], ["1.a.1"]),
    ("belanja_esensial", "Belanja layanan esensial", "naik_baik", 1, [(1, "1.a.2", "resmi", 1)], [], ["1.a.2"]),
    # disimpan tapi belum ditampilkan: datanya tipis atau berupa skor kebijakan
    ("belanja_promiskin", "Belanja pro-miskin", "naik_baik", 0, [(1, "1.b.1", "resmi", 1)], [], ["1.b.1"]),
    ("hak_tanah", "Hak atas tanah", "naik_baik", 0, [(1, "1.4.2", "resmi", 1)], [], ["1.4.2"]),
    ("strategi_bencana", "Strategi nasional risiko bencana", "naik_baik", 0,
     [(1, "1.5.3", "resmi", 1), (11, "11.b.1", "resmi", 0), (13, "13.1.2", "resmi", 0)], [], ["1.5.3"]),
    ("strategi_bencana_daerah", "Strategi risiko bencana di daerah", "naik_baik", 0,
     [(1, "1.5.4", "resmi", 1), (11, "11.b.2", "resmi", 0), (13, "13.1.3", "resmi", 0)], [], ["1.5.4"]),
    # ---- tujuan 2
    ("kurang_pangan", "Ketidakcukupan konsumsi pangan", "turun_baik", 1, [(2, "2.1.1", "resmi", 1)],
     ["pou_provinsi", "pou_kabkota"], ["2.1.1"]),
    ("rawan_pangan", "Rawan pangan sedang atau berat", "turun_baik", 1, [(2, "2.1.2", "resmi", 1)], ["rawan_pangan_provinsi"], ["2.1.2"]),
    ("stunting", "Stunting balita", "turun_baik", 1, [(2, "2.2.1", "resmi", 1)], ["status_gizi_ski2023:Stunting", "stunting_provinsi"], ["2.2.1"]),
    ("gizi_lebih", "Gizi lebih pada balita", "turun_baik", 1, [(2, "2.2.2", "resmi", 1)],
     ["status_gizi_ski2023:Overweight", "gizi_lebih_provinsi"], ["SN_STA_OVWGT", "SN_STA_OVWGTN"]),
    ("balita_kurus", "Balita kurus (wasting)", "turun_baik", 1, [(2, "2.2.2", "resmi", 1)],
     ["status_gizi_ski2023:Wasting"], ["SH_STA_WAST", "SH_STA_WASTN"]),
    ("balita_berat_kurang", "Balita dengan berat badan kurang", "turun_baik", 1, [(2, None, "pendukung", 1)],
     ["status_gizi_ski2023:Underweight"], []),
    ("anemia", "Anemia pada perempuan 15-49 tahun", "turun_baik", 1, [(2, "2.2.3", "resmi", 1)], [], ["2.2.3"]),
    ("keragaman_pangan", "Keragaman pangan minimum", "naik_baik", 1, [(2, "2.2.4", "resmi", 1)], [], ["2.2.4"]),
    ("asi_eksklusif", "Bayi yang mendapat ASI eksklusif", "naik_baik", 1, [(2, None, "pendukung", 1), (3, None, "pendukung", 0)],
     ["asi_eksklusif_provinsi"], []),
    ("ntp", "Nilai tukar petani", "naik_baik", 1, [(2, None, "pendukung", 1), (8, None, "pendukung", 0)], ["ntp_provinsi"], []),
    ("padi_luas", "Luas panen padi", None, 1, [(2, None, "pendukung", 1)], ["padi_provinsi:Luas Panen (ha)"], []),
    ("padi_produksi", "Produksi padi", "naik_baik", 1, [(2, None, "pendukung", 1)], ["padi_provinsi:Produksi (ton)"], []),
    ("padi_hasil", "Hasil padi per hektar", "naik_baik", 1, [(2, None, "pendukung", 1)], ["padi_provinsi:Produktivitas (ku/ha)"], []),
    ("lahan_berkelanjutan", "Lahan pertanian produktif dan berkelanjutan", "naik_baik", 1, [(2, "2.4.1", "resmi", 1)], [], ["2.4.1"]),
    ("plasma_nutfah", "Sumber daya genetik yang diamankan", "naik_baik", 1, [(2, "2.5.1", "resmi", 1)], [], ["2.5.1"]),
    ("ras_ternak", "Ras ternak berisiko punah", "turun_baik", 1, [(2, "2.5.2", "resmi", 1)], [], ["2.5.2"]),
    ("orientasi_pertanian", "Indeks orientasi pertanian belanja pemerintah", "naik_baik", 1, [(2, "2.a.1", "resmi", 1)], [], ["2.a.1"]),
    ("dana_pertanian", "Aliran dana resmi untuk pertanian", None, 1, [(2, "2.a.2", "resmi", 1)], [], ["2.a.2"]),
    ("anomali_harga_pangan", "Anomali harga pangan", "turun_baik", 1, [(2, "2.c.1", "resmi", 1)], [], ["2.c.1"]),
    # disimpan tapi belum ditampilkan: subsidi ekspor berhenti 2018 di angka 0, dua lainnya cuma 1-2 tahun
    ("subsidi_ekspor", "Subsidi ekspor pertanian", "turun_baik", 0, [(2, "2.b.1", "resmi", 1)], [], ["2.b.1"]),
    ("produktivitas_petani_kecil", "Produktivitas produsen pangan", "naik_baik", 0, [(2, "2.3.1", "resmi", 1)], [], ["2.3.1"]),
    ("pendapatan_petani_kecil", "Pendapatan produsen pangan", "naik_baik", 0, [(2, "2.3.2", "resmi", 1)], [], ["2.3.2"]),
]

# Berkas yang bukan dari API BPS, jadi tidak ada di katalog.csv (katalog itu ditulis ulang oleh ambil_bps.py)
SKI = {"sumber": 3, "var_id": "Bab 15", "nama": "Status gizi balita 0-59 bulan menurut kab/kota", "satuan": "Persen", "diambil": "2026-12-17",
       "catatan": "15 kab/kota tidak ditampilkan Kemenkes karena response rate di bawah 70%. Angka nasional dari Bab 14."}

NAMA = {"1206": "Toba", "2100": "Kepulauan Riau", "1900": "Kepulauan Bangka Belitung", "3100": "DKI Jakarta", "3101": "Kepulauan Seribu",
        "3400": "DI Yogyakarta", "6302": "Kotabaru", "7309": "Pangkajene dan Kepulauan", "7371": "Kota Makassar", "7605": "Pasangkayu",
        "8101": "Kepulauan Tanimbar", "9999": "Indonesia"}
PAPUA = "Mulai 2024 angkanya tidak lagi mencakup provinsi baru hasil pemekaran; jangan dibandingkan langsung dengan tahun sebelumnya."
CATATAN_WILAYAH = {"9100": PAPUA, "9400": PAPUA}

SATUAN = {"PERCENT": "Persen", "NUMBER": "Jumlah", "PER_100000_POP": "Per 100.000 penduduk", "CU_USD": "Dolar AS",
          "CU_USD_M": "Juta dolar AS", "INDEX": "Indeks", "Rupiah/kapita/bulan": "Rupiah/kapita/bulan",
          "Rupiah/Kapita/Bulan": "Rupiah/kapita/bulan", "PER_POP_U5": "Persen", "NUM_TH": "Ribu", "NUM_M": "Juta", "SCORE": "Skor",
          "CON_PPP_USD": "Dolar internasional PPP, harga konstan", "CON_USD_M": "Juta dolar AS, harga konstan"}
PERIODE = {"Tahun": "TH", "Tahunan": "TH", "Semester 1 (Maret)": "S1", "Semester 2 (September)": "S2",
           **{b: f"B{i:02}" for i, b in enumerate("Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split(), 1)}}
DAERAH = {"": "total", "Jumlah": "total", "Perkotaan+Perdesaan": "total", "Perkotaan": "perkotaan", "Perdesaan": "perdesaan"}
DIMENSI_UN = {"Location": (0, {"ALLAREA": "total", "URBAN": "perkotaan", "RURAL": "perdesaan"}),
              "Sex": (1, {"BOTHSEX": "total", "FEMALE": "perempuan", "MALE": "laki-laki"}),
              "Age": (2, {"ALLAGE": "total"}), "Quantile": (3, {"_T": "total"}),
              "Type of product": (4, {"RIC": "beras", "WHE": "gandum"})}
KATEGORI = {"stunting_provinsi", "ntp_provinsi"}                 # rincian BPS yang bukan perkotaan/perdesaan

# Angka salah di sumber: tetap disimpan, tidak ditampilkan. (file, jumlah baris, alasan, syarat).
# Jumlahnya ikut diperiksa, jadi kalau BPS memperbaiki datanya, skrip ini berhenti dan daftar ini perlu ditinjau.
JANGGAL = [
    ("garis_kemiskinan_kabkota", 1, "Rp102 per bulan tidak mungkin", lambda r: r["nilai"] == "102"),
    ("miskin_p1_kabkota", 1, "P1 tidak mungkin di atas 100", lambda r: float(r["nilai"]) > 100),
    ("miskin_jumlah_provinsi", 15, "Mengulang angka September 2013",
     lambda r: r["tingkat"] == "nasional" and r["tahun"] <= "2011" and r["periode"].startswith("Semester 2")),
    ("miskin_p1_provinsi", 30, "Mengulang angka 2015",
     lambda r: r["tingkat"] == "nasional" and r["tahun"] <= "2011" and r["periode"].startswith("Semester")),
    ("miskin_p1_provinsi", None, "Nilai 2012 tampak bergeser satu provinsi",
     lambda r: r["tahun"] == "2012" and "6500" <= r["kode_wilayah"] < "9999"),
    ("miskin_p1_provinsi", None, "Jauh di luar angka Maret 2015 dan Maret 2016",
     lambda r: (r["tahun"], r["kode_wilayah"], r["periode"]) == ("2015", "9400", "Semester 2 (September)")),
    ("miskin_p2_provinsi", None, "Jauh di luar angka Maret 2015 dan Maret 2016",
     lambda r: (r["tahun"], r["kode_wilayah"], r["periode"]) == ("2015", "9400", "Semester 2 (September)")),
    *((f, None, "DKI Jakarta tidak punya daerah perdesaan",
       lambda r: r["kode_wilayah"] == "3100" and r["rincian"] == "Perdesaan")
      for f in ("miskin_persen_provinsi", "miskin_jumlah_provinsi", "garis_kemiskinan_provinsi", "miskin_p1_provinsi", "miskin_p2_provinsi")),
]


def baca(nama):
    with open(os.path.join(DATA, nama + ".csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def bulan(file, tahun, periode):
    """Bulan data, atau bulan survei kemiskinan. Yang kedua dasarnya kecocokan baris provinsi antar tabel, lihat data/LAPORAN.md."""
    if periode[0] == "B":
        return int(periode[1:])
    if not file.startswith(("miskin_", "garis_")):
        return None
    if periode != "TH":
        return {"S1": 3, "S2": 9}[periode]
    if file.endswith("_provinsi"):
        return 3 if tahun <= 2011 else None
    return 3 if tahun == 2007 or tahun >= 2015 else 9 if tahun >= 2012 else None


def rincian_bps(file, teks):
    if file in KATEGORI:
        # "Petani" = NTP gabungan semua subsektor
        return ("total",) * 4 + ("total" if teks == "Petani" else teks.lower(),)
    return (DAERAH[teks], "total", "total", "total", "total")


def rincian_un(teks):
    d = ["total"] * 5
    for bagian in teks.split(";"):
        k, v = bagian.split("=", 1)
        if k == "Reporting Type":
            assert v == "G", teks
            continue
        i, peta = DIMENSI_UN[k]
        d[i] = peta.get(v, v)
        assert i in (2, 3) or v in peta, teks
    return tuple(d)


def asal_un(r):
    """UN kadang menulis edisi buku atau nama survei yang berbeda tiap tahun; itu tetap satu seri UN (aslinya pindah ke catatan angka)."""
    teks = r["sumber"]
    if r["seri_kode"] in ("SH_STA_WAST", "SH_STA_WASTN"):
        return "Kompilasi UN dari beberapa survei gizi"
    uis = "UIS Dynamic template based on Statistical Yearbook of Indonesia"
    return uis if teks.startswith(uis) else teks


def isi_wilayah(db, berkas):
    nama = {}
    for f in berkas.values():
        for r in f:
            nama.setdefault(r["kode_wilayah"], (r["wilayah"], r["tingkat"]))
    # Kode Papua sebelum pemekaran (9401) -> kode sekarang (9501), dicocokkan lewat nama.
    baku = {r["kode_wilayah"] for r in berkas["miskin_persen_kabkota"] if r["tahun"] == "2026"} | {"9999"}
    per_nama = {}
    for k in baku:
        if nama[k][1] == "kabkota":
            per_nama.setdefault(nama[k][0], []).append(k)
    lama = {}
    for k in sorted(set(nama) - baku):
        assert k[:2] in ("91", "94") and len(per_nama[nama[k][0]]) == 1, (k, nama[k])
        lama[k] = per_nama[nama[k][0]][0]
    for k in sorted(baku, key=lambda k: (k != "9999", not k.endswith("00"), k)):
        n, t = nama[k]
        induk = {"nasional": None, "provinsi": "9999", "kabkota": k[:2] + "00"}[t]
        db.execute("INSERT INTO wilayah VALUES (?,?,?,?,?)",
                   (k, NAMA.get(k, n.title() if t == "provinsi" else n), t, induk, CATATAN_WILAYAH.get(k)))
    db.executemany("INSERT INTO wilayah_kode_lama VALUES (?,?)", lama.items())
    return lama


def bangun(db):
    db.executescript(SKEMA)
    db.executemany("INSERT INTO sumber VALUES (?,?,?)", [
        (1, "Badan Pusat Statistik (BPS)", "https://www.bps.go.id"),
        (2, "UN SDG Global Database", "https://unstats.un.org/sdgs/dataportal"),
        (3, "Kementerian Kesehatan, Survei Kesehatan Indonesia (SKI) 2023", "https://www.badankebijakan.kemkes.go.id/ski-2023-dalam-angka/")])
    katalog = {r["kode"]: r for r in baca("katalog")} | {"status_gizi_ski2023": SKI}
    un = [r for r in baca("sdg_nasional_un") if r["indikator"].startswith(("1.", "2."))]
    kosong = [r for r in un if r["nilai"] in ("NaN", "<0.5")]    # tidak ada angkanya, atau cuma batas
    un = [r for r in un if r not in kosong]
    print(f"  baris UN tanpa angka, dilewati: {len(kosong)}")
    utama_un = {r["seri_utama"] for r in baca("sdg_indikator_nama")}
    berkas = {f: baca(f) for f in sorted({f.split(":")[0] for x in INDIKATOR for f in x[5]})}
    lama = isi_wilayah(db, berkas)

    rincian = {}
    def id_rincian(d):
        if d not in rincian:
            rincian[d] = db.execute("INSERT INTO rincian (daerah,jenis_kelamin,umur,kuintil,kategori) VALUES (?,?,?,?,?)", d).lastrowid
        return rincian[d]
    id_rincian(("total",) * 5)                                   # selalu id 1

    harapan = {}                                                 # seri_id -> daftar (kunci, nilai) langsung dari CSV
    def simpan(seri, baris):
        harapan[seri] = {b[:5]: b[6] for b in baris}
        assert len(harapan[seri]) == len(baris), seri
        db.executemany("INSERT INTO nilai VALUES (?,?,?,?,?,?,?,?,?,?)", baris)

    terpakai = set()
    for kode, nama, arah, tampil, tujuan, file_bps, kunci_un in INDIKATOR:
        ind = db.execute("INSERT INTO indikator (kode,nama,arah,tampil) VALUES (?,?,?,?)", (kode, nama, arah, tampil)).lastrowid
        db.executemany("INSERT INTO indikator_tujuan VALUES (?,?,?,?,?)", [(ind, *t) for t in tujuan])
        urutan = 0
        def seri_baru(sumber, *isi):
            nonlocal urutan
            urutan += 1
            return db.execute("INSERT INTO seri (indikator_id,sumber_id,kode_asal,nama,satuan,asal,urutan,catatan,diambil)"
                              " VALUES (?,?,?,?,?,?,?,?,?)", (ind, sumber, *isi[:4], urutan, *isi[4:])).lastrowid
        for f in file_bps:
            f, _, satu_rincian = f.partition(":")
            k = katalog[f]
            isi_f = [r for r in berkas[f] if r["nilai"] and (not satu_rincian or r["rincian"] == satu_rincian)]
            if any(PERIODE[r["periode"]][0] == "B" for r in isi_f):            # rata-rata setahun dihitung saat diminta
                isi_f = [r for r in isi_f if PERIODE[r["periode"]] != "TH"]
            # P1/P2 kab/kota: satuan kosong di API, skalanya sama dengan tabel provinsi
            satuan = satu_rincian[satu_rincian.index("(") + 1:-1] if "(" in satu_rincian else SATUAN.get(k["satuan"], k["satuan"]) or "Persen"
            aturan = [j for j in JANGGAL if j[0] == f]
            kena = [0] * len(aturan)
            per_seri = {}
            for r in isi_f:
                per_seri.setdefault(r["seri"], []).append(r)
            # satu tabel BPS bisa berisi beberapa metode: yang datanya terbaru diutamakan
            for asal, R in sorted(per_seri.items(), key=lambda x: -max(int(r["tahun"]) for r in x[1])):
                s = seri_baru(k.get("sumber", 1), k["var_id"], k["nama"], satuan, asal, k["catatan"] or None, k["diambil"])
                baris = []
                for r in R:
                    alasan = None
                    for n, (_, _, a, syarat) in enumerate(aturan):
                        if syarat(r):
                            alasan = a; kena[n] += 1
                    p, th = PERIODE[r["periode"]], int(r["tahun"])
                    w = lama.get(r["kode_wilayah"], r["kode_wilayah"])
                    baris.append((s, w, id_rincian(rincian_bps(f, "" if satu_rincian else r["rincian"])), th, p, bulan(f, th, p),
                                  float(r["nilai"]), None, "janggal" if alasan else "ok",
                                  alasan or ("Estimasi kurang akurat (RSE di atas 25%)" if r.get("mutu") else None)))
                simpan(s, baris)
            for n, (_, jumlah, a, _) in enumerate(aturan):
                assert kena[n] and jumlah in (None, kena[n]), (f, a, kena[n])
                print(f"  janggal: {f}: {a} ({kena[n]} baris)")
        grup = {}
        for r in un:
            if r["indikator"] in kunci_un or r["seri_kode"] in kunci_un:
                grup.setdefault((r["seri_kode"], asal_un(r)), []).append(r)
        # seri utama dulu, lalu yang datanya paling baru dan paling banyak
        for (sk, sumber), R in sorted(grup.items(), key=lambda x: (x[0][0] not in utama_un, -max(int(r["tahun"]) for r in x[1]), -len(x[1]), x[0])):
            catatan = sorted({r["catatan"] for r in R} - {""})
            per_angka = len(catatan) > 1                           # catatan yang berbeda-beda ikut angkanya, bukan serinya
            s = seri_baru(2, sk, R[0]["seri"], SATUAN[R[0]["satuan"]], sumber, None if per_angka else "".join(catatan) or None, None)
            simpan(s, [(s, "9999", id_rincian(rincian_un(r["rincian"])), int(r["tahun"]), "TH", None, float(r["nilai"]), r["sifat"], "ok",
                        " | ".join(x for x in (r["sumber"] if r["sumber"] != sumber else "", r["catatan"] if per_angka else "") if x) or None)
                       for r in R])
            terpakai.add((sk, sumber))
    assert terpakai == {(r["seri_kode"], asal_un(r)) for r in un}, "ada seri UN yang belum dipasangkan"
    # seri bawaan: yang tidak tertinggal >3 tahun dari seri terbaru, lalu yang lebih dari satu tahun, lalu yang punya angka total, lalu urutan teratas
    db.execute("""INSERT INTO bawaan SELECT indikator_id, tingkat, seri_id FROM (
        SELECT s.indikator_id, w.tingkat, s.id AS seri_id,
          ROW_NUMBER() OVER (PARTITION BY s.indikator_id, w.tingkat ORDER BY
            MAX(n.tahun) < (SELECT MAX(n2.tahun) FROM nilai n2 JOIN seri s2 ON s2.id = n2.seri_id JOIN wilayah w2 ON w2.kode = n2.wilayah
                            WHERE s2.indikator_id = s.indikator_id AND w2.tingkat = w.tingkat) - 3, COUNT(DISTINCT n.tahun) = 1, MIN(n.rincian_id) > 1, s.urutan) AS no
        FROM nilai n JOIN seri s ON s.id = n.seri_id JOIN wilayah w ON w.kode = n.wilayah
        GROUP BY s.id, w.tingkat) WHERE no = 1""")
    return harapan


def periksa(db, harapan):
    satu = lambda q: db.execute(q).fetchone()[0]
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert satu("PRAGMA integrity_check") == "ok"
    isi = {}
    for *k, v in db.execute("SELECT seri_id, wilayah, rincian_id, tahun, periode, nilai FROM nilai"):
        isi.setdefault(k[0], {})[tuple(k)] = v
    assert isi == harapan, "isi database berbeda dari CSV"
    assert satu("SELECT count(*) FROM unduhan") == satu("SELECT count(*) FROM nilai")
    assert dict(db.execute("SELECT tingkat, count(*) FROM wilayah GROUP BY 1")) == {"nasional": 1, "provinsi": 38, "kabkota": 514}
    assert satu("SELECT count(*) FROM wilayah w LEFT JOIN wilayah p ON p.kode=w.induk WHERE w.tingkat='kabkota' AND p.tingkat IS NOT 'provinsi'") == 0
    assert satu("SELECT count(*) FROM unduhan WHERE satuan='Persen' AND status='ok' AND nilai NOT BETWEEN 0 AND 100") == 0
    assert satu("SELECT count(*) FROM (SELECT 1 FROM indikator_tujuan GROUP BY indikator_id HAVING sum(utama) <> 1)") == 0


def main():
    sementara = HASIL + ".baru"
    if os.path.exists(sementara):
        os.remove(sementara)
    db = sqlite3.connect(sementara)
    db.execute("PRAGMA foreign_keys = ON")
    with db:
        harapan = bangun(db)
    periksa(db, harapan)
    db.execute("ANALYZE"); db.commit(); db.execute("VACUUM")
    # contoh file unduhan: seri bawaan per tingkat, hanya angka yang layak tampil
    k = db.execute("""SELECT u.* FROM unduhan u JOIN indikator i ON i.kode = u.indikator
        JOIN bawaan b ON b.indikator_id = i.id AND b.tingkat = u.tingkat JOIN seri s ON s.id = b.seri_id AND s.nama = u.seri
        WHERE u.indikator = 'persen_miskin' AND u.status = 'ok' ORDER BY u.tingkat DESC, u.kode_wilayah, u.tahun, u.bulan, u.daerah""")
    with open(os.path.join(DATA, "contoh_unduhan.csv"), "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([[c[0] for c in k.description], *k])
    for t in ("indikator", "seri", "wilayah", "wilayah_kode_lama", "rincian", "nilai", "bawaan"):
        print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
    db.close()
    os.replace(sementara, HASIL)
    print(f"selesai: {HASIL} ({os.path.getsize(HASIL) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
