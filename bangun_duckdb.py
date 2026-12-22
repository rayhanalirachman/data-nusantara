"""Bangun data/database.duckdb dari CSV di data/, hanya indikator hasil kurasi (data/kurasi_indikator.md).

python3 bangun_duckdb.py
Database lama hanya diganti kalau semua pemeriksaan lolos. CSV mentah tidak diubah.
"""
import csv, os, re
from collections import defaultdict
import duckdb
from bangun_db import JANGGAL, NAMA

JANGGAL = JANGGAL + [
    ("rls_kabkota", 3, "Rata-rata lama sekolah 75,8 tahun tidak mungkin", lambda r: float(r["nilai"]) > 25),
    ("ipm_komponen_kabkota", 2, "Umur harapan hidup lebih dari 80 tahun di tengah seri 60-an", lambda r: r["var_id"] == "3" and float(r["nilai"]) > 80),
    # nol yang artinya "belum ada datanya"
    ("pengeluaran_jenis_kelamin_kabkota", 142, "Pengeluaran per kapita 0 = belum ada datanya", lambda r: float(r["nilai"]) == 0),
    ("rls_kabkota", 11, "Rata-rata lama sekolah 0 = belum ada datanya", lambda r: float(r["nilai"]) == 0),
    ("gini_provinsi", 3, "Gini 0 = belum ada datanya", lambda r: float(r["nilai"]) == 0),
    ("hotel_tpk_provinsi", 7, "Hunian hotel 0 di tengah seri = belum ada datanya", lambda r: r["var_id"] == "122" and (r["tahun"], r["periode"]) == ("2015", "Agustus") and float(r["nilai"]) == 0),
    ("industri_mikro_kecil_provinsi", 48, "Provinsi baru Papua belum disurvei terpisah", lambda r: r["kode_wilayah"] in ("9200", "9500", "9600", "9700") and r["tahun"] in ("2022", "2023") and float(r["nilai"]) == 0),
    *((f, None, "DKI Jakarta tidak punya daerah perdesaan", lambda r: r["kode_wilayah"] == "3100" and r["rincian"] == "Perdesaan")
      for f in ("akses_tik_provinsi", "listrik_daerah_provinsi", "kepemilikan_rumah_provinsi", "sanitasi_layak_daerah_provinsi")),
    ("investasi_pma", None, "Tahunan 2011 di tabel 2381 (35.136) jauh dari tabel 1840 (19.474,5) dan dua triwulannya", lambda r: (r["var_id"], r["tahun"], r["periode"]) == ("2381", "2011", "Tahunan")),
]

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
HASIL = os.path.join(DATA, "database.duckdb")

KELOMPOK = ["Ekonomi dan Penduduk", "Tanpa Kemiskinan", "Tanpa Kelaparan", "Kehidupan Sehat dan Sejahtera", "Pendidikan Berkualitas",
            "Kesetaraan Gender", "Air Bersih dan Sanitasi Layak", "Energi Bersih dan Terjangkau", "Pekerjaan Layak dan Pertumbuhan Ekonomi",
            "Industri, Inovasi, dan Infrastruktur", "Berkurangnya Kesenjangan", "Kota dan Permukiman yang Berkelanjutan",
            "Konsumsi dan Produksi yang Bertanggung Jawab", "Penanganan Perubahan Iklim", "Ekosistem Lautan", "Ekosistem Daratan",
            "Perdamaian, Keadilan, dan Kelembagaan yang Tangguh", "Kemitraan untuk Mencapai Tujuan"]  # 0 = di luar SDG

SKEMA = """
CREATE TABLE kelompok (id UTINYINT PRIMARY KEY, nama VARCHAR NOT NULL);           -- 1-17 = tujuan SDG, 0 = ekonomi dan penduduk
CREATE TABLE indikator (kode VARCHAR PRIMARY KEY, nama VARCHAR NOT NULL, arah VARCHAR CHECK (arah IN ('naik_baik','turun_baik')), catatan VARCHAR);
CREATE TABLE indikator_kelompok (kelompok UTINYINT REFERENCES kelompok, indikator VARCHAR REFERENCES indikator, urutan USMALLINT, PRIMARY KEY (kelompok, indikator));
CREATE TABLE wilayah (kode VARCHAR PRIMARY KEY, nama VARCHAR NOT NULL, tingkat VARCHAR NOT NULL, induk VARCHAR, tertinggal BOOLEAN NOT NULL, catatan VARCHAR);
CREATE TABLE pemekaran (induk VARCHAR REFERENCES wilayah, anak VARCHAR REFERENCES wilayah, tahun USMALLINT);  -- tahun pertama PDRB anak terpisah
CREATE TABLE seri (id USMALLINT PRIMARY KEY, indikator VARCHAR NOT NULL REFERENCES indikator, nama VARCHAR NOT NULL, satuan VARCHAR NOT NULL,
  metode VARCHAR, sumber VARCHAR NOT NULL, berkas VARCHAR NOT NULL, var_id VARCHAR, url VARCHAR, catatan VARCHAR, diambil DATE);
CREATE TABLE nilai (seri_id USMALLINT NOT NULL, wilayah VARCHAR NOT NULL, tahun USMALLINT NOT NULL,
  periode VARCHAR NOT NULL,                                                       -- TH, S1/S2, T1-T4, B01-B12
  daerah VARCHAR NOT NULL, jenis_kelamin VARCHAR NOT NULL, umur VARCHAR NOT NULL, kategori VARCHAR NOT NULL,  -- 'Total' = tanpa rincian
  nilai DOUBLE NOT NULL, janggal VARCHAR);                                        -- janggal = alasan angka tidak ditampilkan
"""

S = lambda berkas, var=None, **o: (berkas, str(var) if var is not None else None, o)
# opsi: hanya = regex rincian yang diambil; buang = regex yang dihapus dari teks rincian; kat = kategori tetap; satuan; nama
KONSTAN, BERLAKU = dict(satuan="Miliar rupiah, harga konstan 2010"), dict(satuan="Miliar rupiah, harga berlaku")
LK = dict(hanya=r"\| Harga Konstan 2010$", buang=r" \| Harga Konstan 2010$", **KONSTAN)
LB = dict(hanya=r"\| Harga Berlaku$", buang=r" \| Harga Berlaku$", **BERLAKU)
GIZI = lambda x: [S("status_gizi_ski2023", hanya=f"^{x}$", buang=f"^{x}$"), S("ssgi_semua", kolom=x)]
pp = lambda x: [S(x)]

# kode, nama, arah, kelompok (yang pertama = utama), seri, catatan
N, T = "naik_baik", "turun_baik"
INDIKATOR = [
    ("pdrb_pengeluaran", "PDB/PDRB menurut pengeluaran", N, [0, 8], [
        S("pdrb_kabkota_tahunan_adhk", **KONSTAN), S("pdrb_kabkota_tahunan_adhb", **BERLAKU), S("pdrb_pengeluaran_adhk", **KONSTAN), S("pdrb_pengeluaran_adhb", **BERLAKU),
        S("pdb_pengeluaran_nasional", 1956, **KONSTAN), S("pdb_pengeluaran_nasional", 1955, **BERLAKU)], None),
    ("pdrb_lapangan_usaha", "PDB/PDRB menurut lapangan usaha", N, [0, 8, 9], [
        S("pdrb_kabkota_adhk", **KONSTAN), S("pdrb_kabkota_adhb", **BERLAKU), S("pdrb_prov_adhk", **KONSTAN), S("pdrb_prov_adhb", **BERLAKU),
        S("pdb_nasional_lu", **LK), S("pdb_nasional_lu", **LB)], "Kab/kota 2022-2025 hanya tiga sektor; 17 kategori mulai 2026."),
    ("pdrb_per_kapita", "PDB/PDRB per kapita", N, [0, 8], [
        S("pdrb_per_kapita_provinsi", 288, hanya="Berlaku", buang=".*", satuan="Ribu rupiah, harga berlaku"),
        S("pdrb_per_kapita_provinsi", 288, hanya="Konstan", buang=".*", satuan="Ribu rupiah, harga konstan 2010"),
        S("pdrb_per_kapita_provinsi", 296)], "Kab/kota dihitung: lihat view turunan."),
    ("penduduk", "Jumlah penduduk", None, [0], [S("penduduk_kabkota"), S("penduduk_kabkota_jk")], "Provinsi Papua dan Papua Barat di tabel ini memakai wilayah sebelum pemekaran."),
    ("investasi_asing", "Investasi asing (PMA)", N, [0, 17], [S("investasi_pma", 1840, hanya="^Investasi$", buang=".*"), S("investasi_pma", 2381)], "Pakai tabel tahunan sampai 2023, tabel triwulanan mulai 2024."),
    ("investasi_dalam_negeri", "Investasi dalam negeri (PMDN)", N, [0], [S("investasi_pmdn", 793, satuan="Miliar rupiah"), S("investasi_pmdn", 2373, satuan="Miliar rupiah")], None),
    ("inflasi", "Inflasi", None, [0], pp("inflasi_nasional"), "Provinsi dihitung dari IHK: lihat view turunan."),
    ("ihk", "Indeks harga konsumen", None, [0], [S("ihk", 2261)], None),
    ("ekspor", "Nilai ekspor", N, [0, 17], pp("ekspor_nasional"), None),
    ("impor", "Nilai impor", None, [0, 17], pp("impor_nasional"), None),
    # 1
    ("persen_miskin", "Persentase penduduk miskin", T, [1], [S("miskin_persen_kabkota"), S("miskin_persen_provinsi"), S("miskin_nasional", 184)], "Bulan survei kab/kota tidak seragam: 2012-2014 September, 2015+ Maret."),
    ("jumlah_miskin", "Jumlah penduduk miskin", T, [1], [S("miskin_jumlah_kabkota"), S("miskin_jumlah_provinsi"), S("miskin_nasional", 183)], None),
    ("garis_kemiskinan", "Garis kemiskinan", None, [1], [S("garis_kemiskinan_kabkota"), S("garis_kemiskinan_provinsi"), S("miskin_nasional", 182)], None),
    ("kedalaman_miskin", "Kedalaman kemiskinan (P1)", T, [1], [S("miskin_p1_kabkota", satuan="Indeks"), S("miskin_p1_provinsi", satuan="Indeks"), S("miskin_nasional", 198, satuan="Indeks")], None),
    ("keparahan_miskin", "Keparahan kemiskinan (P2)", T, [1], [S("miskin_p2_kabkota", satuan="Indeks"), S("miskin_p2_provinsi", satuan="Indeks"), S("miskin_nasional", 199, satuan="Indeks")], None),
    ("rumah_sertifikat", "Rumah milik sendiri bersertifikat", N, [1], pp("rumah_sertifikat_provinsi"), None),
    # 2
    ("stunting", "Stunting balita", T, [2], GIZI("Stunting"), None), ("wasting", "Balita kurus (wasting)", T, [2], GIZI("Wasting"), None),
    ("underweight", "Balita berat badan kurang", T, [2], GIZI("Underweight"), None), ("overweight", "Balita gizi lebih", T, [2], GIZI("Overweight"), None),
    ("kurang_pangan", "Ketidakcukupan konsumsi pangan", T, [2], [S("pou_kabkota"), S("pou_provinsi")], None),
    ("rawan_pangan", "Rawan pangan sedang atau berat", T, [2], pp("rawan_pangan_provinsi"), None),
    ("asi_eksklusif", "Bayi yang mendapat ASI eksklusif", N, [2, 3], pp("asi_eksklusif_provinsi"), None),
    ("ntp", "Nilai tukar petani", N, [2], [S("ntp_provinsi", petani=True)], None),
    ("padi_luas", "Luas panen padi", None, [2], [S("padi_provinsi", hanya="^Luas", buang=".*", satuan="Hektar")], None),
    ("padi_produksi", "Produksi padi", N, [2], [S("padi_provinsi", hanya="^Produksi", buang=".*", satuan="Ton")], None),
    # 3
    ("kematian_bayi", "Angka kematian bayi", T, [3], [S("akb_kabkota"), S("akb_provinsi")], None),
    ("kematian_balita", "Angka kematian balita", T, [3], [S("akba_kabkota"), S("akba_provinsi")], None),
    ("persalinan_nakes", "Persalinan ditolong tenaga kesehatan", N, [3], pp("persalinan_nakes_provinsi"), None),
    ("persalinan_faskes", "Persalinan di fasilitas kesehatan", N, [3], pp("persalinan_faskes_provinsi"), None),
    ("imunisasi_dasar", "Imunisasi dasar lengkap", N, [3], [S("survei", "imunisasi")], None),
    ("imunisasi_campak", "Imunisasi campak balita", N, [3], pp("imunisasi_campak_provinsi"), "Turun tajam 2025, kemungkinan definisi berubah menjadi dua dosis; belum dipastikan."),
    ("prevalensi_tbc", "Prevalensi TBC paru", T, [3], [S("survei", "tbc")], None),
    ("malaria", "Insiden malaria", T, [3], pp("malaria_provinsi"), None),
    ("hipertensi", "Hipertensi penduduk 18 tahun ke atas (hasil pengukuran)", T, [3], [S("survei", "hipertensi")], None),
    ("merokok", "Prevalensi merokok", T, [3], [S("merokok_kabkota"), S("merokok_provinsi")], "Mulai 2025 umur 15 tahun ke atas; sebelumnya 10 tahun ke atas."),
    ("unmet_need_kesehatan", "Kebutuhan layanan kesehatan tidak terpenuhi", T, [3], pp("unmet_need_kesehatan_provinsi"), None),
    ("keluhan_kesehatan", "Keluhan kesehatan sebulan terakhir", T, [3], pp("keluhan_kesehatan_provinsi"), None),
    ("jkn", "Peserta Jaminan Kesehatan Nasional", N, [3, 1], pp("jkn_provinsi"), None),
    ("umur_harapan_hidup", "Umur harapan hidup", N, [3, 10], [S("ipm_komponen_kabkota", 414), S("ahh_jenis_kelamin_kabkota", 455), S("ahh_jenis_kelamin_kabkota", 2273), S("ipm_komponen_kabkota", 3)], None),
    ("tfr", "Angka kelahiran total (TFR)", None, [3, 0], [S("tfr_kabkota", 2802), S("tfr_kabkota", "s2211"), S("tfr_provinsi", 2801), S("tfr_provinsi", 1399), S("tfr_provinsi", "s2210")], None),
    ("kontrasepsi", "Pemakaian kontrasepsi", N, [3], pp("kontrasepsi_provinsi"), None),
    # 4
    ("rata_lama_sekolah", "Rata-rata lama sekolah", N, [4, 10], [S("rls_kabkota", 415), S("rls_kabkota", 459), S("rls_provinsi"), S("rls_kabkota", 5)], None),
    ("harapan_lama_sekolah", "Harapan lama sekolah", N, [4, 10], [S("hls_kabkota", 417), S("hls_kabkota", 457)], None),
    ("apk", "Angka partisipasi kasar", N, [4], pp("apk_provinsi"), None), ("apm", "Angka partisipasi murni", N, [4], pp("apm_provinsi"), None),
    ("aps", "Angka partisipasi sekolah", N, [4], pp("aps_provinsi"), None), ("apk_paud", "APK PAUD", N, [4], pp("apk_paud_provinsi"), None),
    ("apk_pt", "APK perguruan tinggi", N, [4], pp("apk_pt_provinsi"), None),
    # 5
    ("ipg", "Indeks Pembangunan Gender", N, [5], pp("ipg_kabkota"), None), ("idg", "Indeks Pemberdayaan Gender", N, [5], pp("idg_kabkota"), None),
    ("ikg", "Indeks Ketimpangan Gender", T, [5], pp("ikg_kabkota"), None),
    ("perempuan_parlemen", "Keterlibatan perempuan di parlemen", N, [5], [S("idg_komponen_kabkota", 464)], None),
    ("perempuan_profesional", "Perempuan sebagai tenaga profesional", N, [5], [S("idg_komponen_kabkota", 466)], None),
    ("pendapatan_perempuan", "Sumbangan pendapatan perempuan", N, [5], [S("idg_komponen_kabkota", 467)], None),
    # 6
    ("air_minum", "Akses air minum layak", N, [6, 1], [S("air_minum_kabkota"), S("air_minum_provinsi"), S("air_layak_daerah_provinsi")], "Definisi layak berubah di seri panjang; belum dicek tahun patahannya."),
    ("sanitasi", "Akses sanitasi layak", N, [6, 1], [S("sanitasi_kabkota"), S("sanitasi_provinsi"), S("sanitasi_layak_daerah_provinsi")], "Definisi layak berubah di seri panjang; belum dicek tahun patahannya."),
    ("air_aman", "Air minum dikelola secara aman", N, [6], pp("air_aman_provinsi"), None),
    ("sanitasi_aman", "Sanitasi dikelola secara aman", N, [6], [S("sanitasi_aman_provinsi", 2179), S("sanitasi_aman_provinsi", 2749)], None),
    ("bab_sembarangan", "Buang air besar sembarangan", T, [6], pp("babs_provinsi"), None),
    ("cuci_tangan", "Fasilitas cuci tangan dengan sabun dan air", N, [6], pp("cuci_tangan_provinsi"), None),
    # 7
    ("listrik", "Rumah tangga dengan penerangan listrik", N, [7, 1], [S("listrik_kabkota"), S("listrik_provinsi"), S("listrik_daerah_provinsi", 853)], None),
    ("bahan_bakar_masak", "Bahan bakar utama untuk memasak", None, [7], pp("bahan_bakar_memasak_provinsi"), "2017-2020 kosong di sumber."),
    ("listrik_distribusi", "Listrik yang didistribusikan", None, [7], [S("listrik_pembangkit_provinsi", 859)], None),
    ("kapasitas_listrik", "Kapasitas terpasang pembangkit listrik", None, [7], [S("listrik_pembangkit_provinsi", 869, satuan="Megawatt")], None),
    ("bauran_ebt", "Bauran energi terbarukan", N, [7, 12], pp("bauran_ebt_esdm_nasional") + pp("energi_terbarukan_nasional"), "2025 prognosa. Seri ESDM dan BPS tidak disambung."),
    # 8
    ("pengangguran", "Tingkat pengangguran terbuka", T, [8], [S("tpt_kabkota"), S("tpt_provinsi"), S("tpt_triwulan_provinsi")], "Bandingkan kab/kota dengan angka provinsi bulan Agustus."),
    ("tpak", "Tingkat partisipasi angkatan kerja", N, [8, 5], [S("tpak_jenis_kelamin_kabkota"), S("tpak_provinsi")], "Kab/kota hanya laki-laki dan perempuan, tanpa total."),
    ("angkatan_kerja", "Jumlah angkatan kerja", None, [8], [S("angkatan_kerja_provinsi", 2394, hanya="^[^%]"), S("angkatan_kerja_provinsi", 2395, kat="Bukan angkatan kerja")], None),
    ("setengah_pengangguran", "Setengah pengangguran", T, [8], pp("setengah_pengangguran_provinsi"), None),
    ("pekerja_informal", "Pekerja informal", T, [8], pp("pekerja_informal_provinsi"), None),
    ("neet", "Pemuda tidak sekolah, bekerja, atau pelatihan (NEET)", T, [8], pp("neet_provinsi"), None),
    ("pekerja_sektor", "Penduduk bekerja menurut lapangan usaha", None, [8, 9], [S("pekerja_sektor_kabkota", tiga_sektor=True), S("pekerja_sektor_provinsi")],
     "Kab/kota hanya tiga sektor; sektor industri di sana mencakup pertambangan, listrik, air, dan konstruksi."),
    ("pekerja_status", "Penduduk bekerja menurut status pekerjaan", None, [8], pp("status_pekerjaan_provinsi"), None),
    ("upah_jam", "Upah rata-rata per jam", N, [8], pp("upah_jam_provinsi"), None),
    ("upah_minimum", "Upah minimum provinsi", None, [8], pp("ump_provinsi"), "Berhenti di 2020."),
    ("hunian_hotel", "Tingkat penghunian kamar hotel", N, [8], [S("hotel_tpk_provinsi", 282), S("hotel_tpk_provinsi", 122, kat="Hotel Berbintang")], None),
    # 9
    ("imk_usaha", "Jumlah industri mikro dan kecil", N, [9], [S("industri_mikro_kecil_provinsi", 440)], None),
    ("imk_tenaga_kerja", "Tenaga kerja industri mikro dan kecil", N, [9], [S("industri_mikro_kecil_provinsi", 441)], None),
    ("imk_nilai_tambah", "Nilai tambah industri mikro dan kecil", N, [9], [S("industri_mikro_kecil_provinsi", 444)], None),
    ("penumpang_kapal", "Penumpang domestik kapal", None, [9], [S("penumpang_provinsi", 2022)], None),
    ("penumpang_pesawat", "Penumpang domestik pesawat", None, [9], [S("penumpang_provinsi", 2024)], None),
    ("barang_kapal", "Bongkar muat barang kapal", None, [9], [S("barang_bongkar_muat_provinsi", 2753)], None),
    ("barang_pesawat", "Bongkar muat barang pesawat", None, [9], [S("barang_bongkar_muat_provinsi", 2754)], None),
    # 10
    ("gini", "Rasio Gini", T, [10], pp("gini_provinsi"), None),
    ("ipm", "Indeks Pembangunan Manusia", N, [10], [S("ipm_kabkota", 2205), S("ipm_kabkota", 413), S("ipm_provinsi", 2207), S("ipm_provinsi", 494), S("ipm_jenis_kelamin_kabkota"), S("ipm_kabkota", 7), S("ipm_provinsi", 202)],
     "Metode lama dan baru tidak disambung."),
    ("pengeluaran_per_kapita", "Pengeluaran per kapita disesuaikan", N, [10], [S("ipm_komponen_kabkota", 416), S("pengeluaran_jenis_kelamin_kabkota"), S("ipm_komponen_kabkota", 6)], None),
    # 11, 12, 13, 15
    ("hunian_layak", "Rumah tangga dengan hunian layak", N, [11], [S("hunian_layak_kabkota"), S("hunian_layak_provinsi")], None),
    ("luas_lantai", "Luas lantai minimal 7,2 m2 per kapita", N, [11], pp("luas_lantai_layak_kabkota"), None),
    ("rumah_sendiri", "Rumah milik sendiri", N, [11], [S("kepemilikan_rumah_provinsi", 849), S("kepemilikan_rumah_provinsi", 836)], None),
    ("rumah_sewa", "Rumah kontrak atau sewa", None, [11], [S("kepemilikan_rumah_provinsi", 850)], None),
    ("iklh", "Indeks Kualitas Lingkungan Hidup", N, [11, 15], [S("iklh_kabkota", "klh_iklh"), S("iklh_provinsi", 2531)], "Rumus kab/kota berbeda dari provinsi."),
    ("iklh_komponen", "Komponen kualitas lingkungan (air, udara, lahan, laut, gambut)", N, [11, 15], [
        S("iklh_kabkota", "klh_ika", kat="Indeks Kualitas Air"), S("iklh_kabkota", "klh_iku", kat="Indeks Kualitas Udara"), S("iklh_kabkota", "klh_iktl", kat="Indeks Kualitas Tutupan Lahan (IKTL)"),
        S("iklh_kabkota", "klh_ikl", kat="Indeks Kualitas Lahan (IKL)"), S("iklh_kabkota", "klh_ikeg", kat="Indeks Kualitas Ekosistem Gambut (IKEG)"), S("iklh_provinsi", 2532)], None),
    ("sampah", "Timbulan, pengurangan, dan penanganan sampah", None, [11, 12], [S("sampah_sipsn2024_kabkota", satuan="Ton per tahun", buang=r" \(.*\)$"),
        S("sampah_sipsn_kabkota", hanya="^Timbulan", buang=r" \(.*\)$", satuan="Ton per hari")], None),
    ("sampah_terkelola", "Sampah terkelola", N, [11, 12], [S("sampah_sipsn_kabkota", hanya="^Sampah terkelola", buang=".*", satuan="Persen")], "Potret 19 Desember 2026."),
    ("ikps", "Indeks Kinerja Pengelolaan Sampah", N, [12], [S("ikps_kabkota", "klh_ikps"), S("ikps_kabkota", "klh_ikps_komponen")], "Rapor kinerja pemda, bukan kondisi sampah."),
    ("emisi_grk", "Emisi gas rumah kaca menurut sektor", T, [13], [S("emisi_grk_klh_nasional"), S("emisi_grk_nasional", hanya=r"^TOTAL EMISI \|", buang=r"^TOTAL EMISI \| ")], "Seri BPS tanpa sektor hutan dan lahan."),
    ("kehilangan_pohon", "Kehilangan tutupan pohon", T, [15], [S("gfw_tutupan_pohon_kabkota", hanya="^Kehilangan", buang=".*", satuan="Hektar"), S("gfw_tutupan_pohon_provinsi", hanya="^Kehilangan", buang=".*", satuan="Hektar")],
     "Bukan deforestasi. Tampilkan mulai 2011. Lima kab/kota Kalimantan Utara hanya sampai 2020."),
    ("tutupan_pohon_2000", "Luas tutupan pohon tahun 2000", None, [15], [S("gfw_tutupan_pohon_kabkota", hanya="pohon 2000", buang=".*", satuan="Hektar"), S("gfw_tutupan_pohon_provinsi", hanya="pohon 2000", buang=".*", satuan="Hektar")], "Pembanding untuk kehilangan tutupan pohon."),
    # 16, 17
    ("risiko_kejahatan", "Risiko terkena tindak pidana", T, [16], [S("tindak_pidana_polda", 299)], "Hanya kasus yang tercatat polisi; wilayah Polda tidak persis provinsi."),
    ("jumlah_kejahatan", "Jumlah tindak pidana", T, [16], [S("tindak_pidana_polda", 101)], "Hanya kasus yang tercatat polisi."),
    ("penyelesaian_kejahatan", "Penyelesaian tindak pidana", N, [16], [S("tindak_pidana_polda", 297)], "Bisa lebih dari 100 persen karena kasus tahun sebelumnya ikut dihitung."),
    ("demokrasi", "Indeks Demokrasi Indonesia", N, [16], [S("idi_metode_baru_provinsi", 2159), S("idi_metode_baru_provinsi", 2160)], "Metode baru, jangan disambung ke metode lama."),
    ("akta_kelahiran", "Anak yang memiliki akta kelahiran", N, [16], [S("akta_kelahiran_provinsi", 2014)], None),
    ("akta_kelahiran_40", "Anak yang memiliki akta kelahiran, 40% terbawah", N, [16], [S("akta_kelahiran_provinsi", 1570)], None),
    ("internet_rumah", "Rumah tangga yang mengakses internet", N, [17, 9], [S("akses_tik_provinsi", 398)], None),
    ("internet_penduduk", "Penduduk yang mengakses internet", N, [17, 9], [S("akses_tik_provinsi", 406)], None),
]

# Buku survei Kemenkes: hanya tabel yang sudah dicek ke halaman PDF (data/usulan_tujuan3.md). berkas, syarat, nama seri
SURVEI = {
    "imunisasi": [("riskesdas_semua", dict(buku="riskesdas_2013_dalam_angka", tabel="15.3", kolom="Kelengkapan imunisasi dasar | Lengkap"), "Riskesdas 2013"),
                  ("riskesdas_semua", dict(tahun="2018", tabel="15.4.3", kolom="Lengkap | %"), "Riskesdas 2018"),
                  ("ski2023_semua", dict(tabel="13.53", kolom="Kelengkapan Imunisasi dasar (%) | Lengkap"), "SKI 2023"),
                  ("ssgi_semua", dict(tahun="2021", sumber_tabel="hal. 43"), "SSGI 2021"),
                  ("ssgi_semua", dict(tahun="2024", sumber_tabel="Tabel 5.113", kolom="Kelengkapan Imunisasi Dasar | Lengkap"), "SSGI 2024")],
    "tbc": [("riskesdas_semua", dict(tahun="2018", tabel="5.3.1", ukuran="persen"), "Riskesdas 2018"), ("ski2023_semua", dict(tabel="6.14", ukuran="persen"), "SKI 2023")],
    "hipertensi": [("riskesdas_semua", dict(buku="riskesdas_2013_dalam_angka", tabel="7.4", kolom="Hipertensi | Pengukuran | U"), "Riskesdas 2013"),
                   ("riskesdas_semua", dict(tahun="2018", tabel="6.5.3", ukuran="persen"), "Riskesdas 2018"),
                   ("ski2023_semua", dict(tabel="7.36", kolom="Hipertensi berdasarkan Hasil Pengukuran | %"), "SKI 2023")]}
LEMBAGA = {"iklh_kabkota": "Kementerian Lingkungan Hidup", "ikps_kabkota": "Kementerian Lingkungan Hidup", "emisi_grk_klh_nasional": "Kementerian Lingkungan Hidup",
           "sampah_sipsn2024_kabkota": "Kementerian Lingkungan Hidup (SIPSN)", "sampah_sipsn_kabkota": "Kementerian Lingkungan Hidup (SIPSN)",
           "bauran_ebt_esdm_nasional": "Kementerian ESDM", "gfw_tutupan_pohon_kabkota": "Global Forest Watch", "gfw_tutupan_pohon_provinsi": "Global Forest Watch"}
KEMENKES = ("Kementerian Kesehatan", "https://www.badankebijakan.kemkes.go.id/")

BULAN = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
PERIODE = {"Tahun": "TH", "Tahunan": "TH", "Snapshot 2026-12-19": "TH", "Semester 1 (Maret)": "S1", "Semester 2 (September)": "S2",
           **{f"Triwulan {r}": f"T{i}" for i, r in enumerate(("I", "II", "III", "IV"), 1)}, **{b: f"B{i:02}" for i, b in enumerate(BULAN, 1)}}
DAERAH = {"kota": "Perkotaan", "perkotaan": "Perkotaan", "desa": "Perdesaan", "perdesaan": "Perdesaan"}
JK = {"laki-laki": "Laki-laki", "perempuan": "Perempuan"}
TOTAL = {"", "jumlah", "total", "tfr", "indonesia", "kota+desa", "perkotaan+perdesaan", "pdrb", "produk domestik regional bruto", "8. produk domestik bruto", "c. produk domestik bruto"}


def baca(nama):
    with open(os.path.join(DATA, nama + ".csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def rincian(teks, o):
    """Teks rincian -> (daerah, jenis_kelamin, umur, kategori)."""
    if "buang" in o: teks = re.sub(o["buang"], "", teks)
    if o.get("petani") and teks == "Petani": teks = ""                 # NTP gabungan semua subsektor
    if o.get("tiga_sektor") and teks == "Industri Pengolahan": teks = "Industri (termasuk tambang, listrik, air, konstruksi)"  # = B+C+D+E+F tabel 2333
    d, kat = ["Total", "Total", "Total"], []
    for b in teks.split(" | "):
        k = b.strip().lower()
        if k in TOTAL: continue
        if k in DAERAH: d[0] = DAERAH[k]
        elif k in JK: d[1] = JK[k]
        elif re.fullmatch(r"\d+-\d+|\d+\+", k): d[2] = k
        else: kat.append(b.strip())
    if "kat" in o: kat.append(o["kat"])
    return (*d, " | ".join(kat) or "Total")


def ssgi_gizi(x):
    """SSGI 2021, 2022 (grafik), 2024 (tabel 4.1 dan 4.3-4.40). Halaman provinsi diutamakan bila provinsi muncul lagi di halaman kab/kota."""
    pola = {"Stunting": "STUNT", "Wasting": "WAST", "Underweight": "UNDERWEIGHT", "Overweight": "OVERWEIGHT"}[x]
    out = {}
    for r in sorted((r for r in SEMUA["ssgi_semua"] if r["kode_wilayah"] and r["nilai"]), key=lambda r: int(re.search(r"\d+", r["halaman_pdf"]).group())):
        k = r["kolom"]
        cocok = k.startswith("PREVALENSI BALITA " + pola) if r["tahun"] in ("2021", "2022") else r["tahun"] == "2024" and k == "Status Gizi Balita | " + x and re.fullmatch(r"Tabel 4\.(1|[3-9]|[1-4]\d)", r["sumber_tabel"])
        if not cocok or (x == "Wasting" and r["sumber_tabel"] == "Tabel 4.1" and r["tanda"]): continue  # tiga sel Papua bergeser di buku
        kunci = (r["kode_wilayah"], r["tahun"])
        if kunci in out and float(out[kunci]["nilai"]) != float(r["nilai"]): BEDA.append((x, kunci, out[kunci]["nilai"], r["nilai"], r["halaman_pdf"]))
        out.setdefault(kunci, r)
    return [dict(kode_wilayah=k, tahun=t, periode="Tahun", rincian="", nilai=r["nilai"], seri="SSGI") for (k, t), r in out.items()]


def survei(kunci):
    for f, syarat, nama in SURVEI[kunci]:
        R = [r for r in SEMUA[f] if r["kode_wilayah"] and r["nilai"] and all(r.get(a) == b for a, b in syarat.items())]
        assert 34 <= len(R) <= 39 and len({r["kode_wilayah"] for r in R}) == len(R), (kunci, nama, len(R))
        yield nama, [dict(kode_wilayah=r["kode_wilayah"], tahun=nama[-4:], periode="Tahun", rincian="", nilai=r["nilai"], seri=nama) for r in R]


SEMUA, BEDA = {}, []


def isi_wilayah(db):
    nama, norm = {}, lambda s: re.sub(r"[^a-z]", "", re.sub(r"^kab(upaten|\.)\s*", "", s.lower()))
    M = baca("miskin_persen_kabkota")
    for r in M:
        if r["tahun"] == "2026": nama[r["kode_wilayah"]] = r["wilayah"]
    kab = {k: n for k, n in nama.items() if not k.endswith("00")}
    assert len(kab) == 514 and len(nama) == 552, (len(kab), len(nama))
    ting = {r["kode_wilayah"] for r in baca("miskin_kab_tertinggal")}
    # kode lama (Papua 91xx/94xx, Bulungan dkk 64xx) -> kode sekarang, lewat nama
    per = defaultdict(list)
    for k, n in kab.items(): per[norm(n)].append(k)
    baris = [("9999", "Indonesia", "nasional", None, False, None)]
    for k, n in sorted(nama.items()):
        prov = k.endswith("00")
        cat = "Sejak pemekaran, wilayahnya lebih kecil daripada tahun-tahun sebelumnya; jangan dibandingkan langsung." if k in ("9100", "9400") else None
        baris.append((k, NAMA.get(k, n.title() if prov else n), "provinsi" if prov else "kabkota", "9999" if prov else k[:2] + "00", k in ting, cat))
    db.executemany("INSERT INTO wilayah VALUES (?,?,?,?,?,?)", baris)
    def petakan(k, n):
        if len(k) == 2: k += "00"                                      # sebagian berkas menulis kode provinsi dua digit
        if k == "9999" or k in nama: return k
        c = per[norm(n)]
        assert k[:2] in ("91", "94", "64") and len(c) == 1, (k, n, c)
        return c[0]
    return petakan


def main():
    baru = HASIL + ".baru"
    if os.path.exists(baru): os.remove(baru)
    db = duckdb.connect(baru); db.execute(SKEMA)
    db.executemany("INSERT INTO kelompok VALUES (?,?)", list(enumerate(KELOMPOK)))
    petakan = isi_wilayah(db)
    katalog = {(r["kode"], r["var_id"]): r for r in baca("katalog")}
    for f in ("riskesdas_semua", "ski2023_semua", "ssgi_semua"): SEMUA[f] = baca(f)
    urut, sid, harap = defaultdict(int), 0, {}
    tmp = os.path.join(DATA, "nilai.sementara.tsv"); w = csv.writer(tf := open(tmp, "w", newline="", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE, quotechar=None)
    kena = defaultdict(int)
    for kode, nama, arah, kel, daftar, catatan in INDIKATOR:
        db.execute("INSERT INTO indikator VALUES (?,?,?,?)", (kode, nama, arah, catatan))
        for g in kel: urut[g] += 1; db.execute("INSERT INTO indikator_kelompok VALUES (?,?,?)", (g, kode, urut[g]))
        for berkas, var, o in daftar:
            if berkas == "survei": grup = [(n, None, R) for n, R in survei(var)]
            elif berkas == "ssgi_semua": grup = [("SSGI 2021, 2022, 2024", None, ssgi_gizi(o["kolom"]))]
            else:
                per = defaultdict(list)
                for r in SEMUA.setdefault(berkas, baca(berkas)):
                    if (var is None or r["var_id"] == var) and r["nilai"] and re.search(o.get("hanya", ""), r["rincian"] or ""): per[r["seri"], r["var_id"]].append(r)
                grup = [(s, v, R) for (s, v), R in sorted(per.items(), key=lambda x: -max(int(r["tahun"]) for r in x[1]))]
            assert grup, (kode, berkas, var)
            for metode, v, R in grup:
                sid += 1
                k = katalog.get((berkas, v)) or next((x for (a, _), x in katalog.items() if a == berkas), None)
                if k:
                    sumber = LEMBAGA.get(berkas, "Badan Pusat Statistik")
                    assert berkas in LEMBAGA or "bps.go.id" in k["url_tanpa_key"], berkas
                    isi = (k["nama"], o.get("satuan") or k["satuan"], metode, sumber, berkas, v or None, k["url_tanpa_key"], k["catatan"] or None, k["diambil"] or None)
                else:
                    assert berkas in ("survei", "ssgi_semua", "status_gizi_ski2023"), berkas
                    isi = (f"{nama}, {metode}", "Persen", metode, KEMENKES[0], berkas, None, KEMENKES[1], None, None)
                assert isi[1], ("satuan kosong", berkas, v)
                db.execute("INSERT INTO seri VALUES (?,?,?,?,?,?,?,?,?,?,?)", (sid, kode, *isi))
                aturan = [j for j in JANGGAL if j[0] == berkas]
                n = 0
                for r in R:
                    alasan = None
                    for j in aturan:
                        if j[3](r): alasan = j[2]; kena[berkas, j[2]] += 1
                    kw = r["kode_wilayah"]; kw = petakan(kw, r["wilayah"]) if "wilayah" in r else petakan_kode(kw, petakan)
                    w.writerow((sid, kw, r["tahun"], PERIODE[r["periode"]], *rincian(r["rincian"] or "", o), repr(float(r["nilai"])), alasan or "")); n += 1
                harap[sid] = (n, sum(float(r["nilai"]) for r in R))
    tf.close()
    for f, jumlah, a, _ in JANGGAL:
        if f in SEMUA: assert kena[f, a] and jumlah in (None, kena[f, a]), (f, a, kena[f, a])
    db.execute(f"INSERT INTO nilai SELECT * REPLACE (nullif(janggal,'') AS janggal) FROM read_csv('{tmp}', header=false, all_varchar=true, delim='\t', quote='', escape='', names=['seri_id','wilayah','tahun','periode','daerah','jenis_kelamin','umur','kategori','nilai','janggal']) t ORDER BY seri_id::INT, tahun, periode, wilayah")
    os.remove(tmp)
    db.execute(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "turunan.sql"), encoding="utf-8").read())
    cek(db, harap)
    db.execute("CHECKPOINT"); db.close(); os.replace(baru, HASIL)
    print("ditulis", HASIL, f"{os.path.getsize(HASIL) / 1e6:.1f} MB")


def petakan_kode(k, petakan, _c={}):
    """Berkas survei hanya punya kode; nama kode lama diambil dari berkas kemiskinan."""
    if not _c: _c.update({r["kode_wilayah"]: r["wilayah"] for r in baca("miskin_persen_kabkota")} | {r["kode_wilayah"]: r["wilayah"] for r in baca("ipm_kabkota")})
    return petakan(k, _c.get(k, k))


def cek(db, harap):
    q = lambda s: db.execute(s).fetchall()
    for s, n, j in q("SELECT seri_id, count(*), sum(nilai) FROM nilai GROUP BY 1"):
        assert harap[s][0] == n and abs(harap[s][1] - j) <= 1e-9 * max(1, abs(j)) * n, (s, harap[s], n, j)
    assert len(harap) == q("SELECT count(DISTINCT seri_id) FROM nilai")[0][0]
    ganda = q("""SELECT s.berkas, s.var_id, n.wilayah, n.tahun, n.periode, n.kategori, count(*) FROM nilai n JOIN seri s ON s.id=n.seri_id
                 GROUP BY s.berkas, s.var_id, n.wilayah, n.tahun, n.periode, n.kategori, n.seri_id, n.daerah, n.jenis_kelamin, n.umur HAVING count(*)>1""")
    assert not ganda, (len(ganda), ganda[:5])
    assert not q("SELECT DISTINCT wilayah FROM nilai ANTI JOIN wilayah ON wilayah=kode")
    assert not q("SELECT kode FROM indikator ANTI JOIN seri ON kode=indikator")
    # contoh yang sudah dicocokkan ke sumber sebelumnya
    satu = lambda i, w, t, x="": q(f"SELECT n.nilai FROM nilai n JOIN seri s ON s.id=n.seri_id WHERE s.indikator='{i}' AND n.wilayah='{w}' AND n.tahun={t} AND n.daerah='Total' {x}")[0][0]
    assert satu("hipertensi", "9999", 2023) == 30.8 and satu("imunisasi_dasar", "9999", 2024) == 56.1 and satu("stunting", "9999", 2024) == 19.8
    for x in BEDA: print("  SSGI beda antar halaman, dipakai yang pertama:", x)
    print("cek OK:", *(f"{t} {q(f'SELECT count(*) FROM {t}')[0][0]:,}" for t in ("indikator", "seri", "nilai", "wilayah", "turunan")), sep="  ")


if __name__ == "__main__":
    main()
