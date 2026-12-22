#!/usr/bin/env python3
"""Tujuan 12-13 (non-BPS): IKPS dan SIPSN 2024 per kab/kota, emisi GRK nasional (portal statistik KemenLH), bauran EBT nasional (ESDM).

Pakai:  python3 -I ambil_non_bps_tujuan12.py <folder proyek>
Hanya membaca berkas yang sudah diunduh di data/raw/klh dan data/raw/esdm (URL di sumber.csv masing-masing).
Menulis ikps_kabkota.csv, sampah_sipsn2024_kabkota.csv, bauran_ebt_esdm_nasional.csv,
emisi_grk_klh_nasional.csv dan barisnya di katalog.csv.
"""
import csv, json, os, re, sys
from datetime import date
import pymupdf

ROOT = sys.argv[1]
sys.path.insert(0, ROOT)
from olah_pdf_klh import norm, PROV_ALIAS, KAB_ALIAS  # aturan nama yang sama dengan IKLH

DATA = os.path.join(ROOT, "data")
KLH = os.path.join(DATA, "raw", "klh")
PORTAL = "https://statistik.kemenlh.go.id"
KOLOM = ["kode_wilayah", "wilayah", "tingkat", "rincian", "tahun", "periode", "nilai", "seri", "var_id"]
HARI = date.today().isoformat()
# dataset komponen IKPS 2024 menamai baris no. 506 "Kabupaten Mappi" padahal ibukotanya Enarotali (= Paniai); total IKPS-nya dicek sama
SALAH_NAMA = {("Kabupaten Mappi", "Enarotali"): "Kabupaten Paniai"}

# Bauran EBT dalam energi primer, laporan kinerja Ditjen EBTKE 2025 hal. PDF 54-55 (angka 2021-2024 sudah direvisi ESDM;
# beda dengan tabel BPS 1824 yang berhenti di 2022). 2025 = prognosa akhir tahun.
BAURAN = {"2021": "11,7", "2022": "11,9", "2023": "13,29", "2024": "14,65", "2025": "15,75"}
KOMPONEN = {"indikator_kebijakan": "Kebijakan", "indikator_sdm": "SDM", "indikator_sarana_prasarana": "Sarana prasarana",
            "indikator_anggaran": "Anggaran", "indikator_sosialisasipemahaman": "Sosialisasi/pemahaman",
            "indikator_acceptabiliyimplementasi": "Akseptabilitas/implementasi", "indikator_capaianoutput": "Capaian output",
            "indikator_outcome": "Outcome", "indikator_dampak": "Dampak"}


def angka(s):
    s = (s or "").replace("\xa0", "").replace(",", "").strip()
    return None if s in ("", "-") else float(s)


def pencocok():
    kab = [f["properties"] for f in json.load(open(os.path.join(DATA, "geo", "kabkota.geojson")))["features"]]
    prov = {PROV_ALIAS.get(norm(f["properties"]["nama"]), norm(f["properties"]["nama"])): f["properties"]["kode"][:2]
            for f in json.load(open(os.path.join(DATA, "geo", "provinsi.geojson")))["features"]}
    idx = {(k["kode"][:2], norm(n.replace("KABUPATEN ", ""))): k for k in kab for n in (k["nama_geo"], k["nama"])}

    def cari(nama, provinsi):
        nama = re.sub(r"\bKep\.\s*", "Kepulauan ", re.sub(r"\bAdm\.\s*", "", nama))  # "Kota Adm. Jakarta Barat", "Kab. Kep. ..."
        nm = norm(nama); nm = KAB_ALIAS.get(nm, nm)
        pv = norm(provinsi); kp = prov.get(PROV_ALIAS.get(pv, pv))
        k = idx.get((kp, nm))
        if not k:  # provinsi lama (Papua sebelum pemekaran): cocokkan nama saja bila unik
            cand = {x["kode"]: x for (p2, n2), x in idx.items() if n2 == nm}
            k = next(iter(cand.values())) if len(cand) == 1 else None
        return k
    return cari


def tulis(kode, rows):
    kunci = [(r[0], r[3], r[4], r[8]) for r in rows]
    assert len(kunci) == len(set(kunci)), (kode, "baris ganda")
    rows.sort(key=lambda r: (r[8], r[0], r[3], r[4]))
    with open(os.path.join(DATA, kode + ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(KOLOM); w.writerows(rows)
    print("tulis", kode, len(rows), "baris")


def katalog(baris):
    kp = os.path.join(DATA, "katalog.csv")
    kode = {b["kode"] for b in baris}
    with open(kp, encoding="utf-8") as f: rd = csv.reader(f); head = next(rd); lama = [r for r in rd if r[0] not in kode]
    for b in baris: lama.append([b.get(h, "") for h in head])
    with open(kp, "w", newline="", encoding="utf-8") as f: w = csv.writer(f); w.writerow(head); w.writerows(lama)


def main():
    cari = pencocok(); gagal = []; kat = []

    # IKPS 2020-2024 per kab/kota + nasional; baris kelompok kota (metropolitan/besar/sedang/kecil) dilewati
    seri = "Portal Statistik KemenLH/BPLH, Indeks Kinerja Pengelolaan Sampah (IKPS)"
    rows, buang = [], []
    for r in json.load(open(os.path.join(KLH, "portal_ikps_2020_2024.json"), encoding="utf-8"))["data"]["details"]:
        if r["no"].startswith("INDEKS KINERJA PENGELOLAAN SAMPAH NASIONAL"): k = {"kode": "9999", "nama": "Indonesia"}; tk = "nasional"
        elif r["no"].isdigit():
            k = cari(r["kabkota"], r["provinsi"]); tk = "kabkota"
            if not k: gagal.append(("ikps", r["kabkota"], r["provinsi"])); continue
        else: continue
        for t in range(2020, 2025):
            v = angka(r[f"ikps_{t}"])
            if v is None: continue
            if v > 100: buang.append((k["kode"], t, r[f"ikps_{t}"])); continue  # salah ketik di sumber (2020: 327,01; 323,66; 145,32), tidak ditebak
            assert 0 <= v <= 100, r
            rows.append([k["kode"], k["nama"], tk, "", str(t), "Tahun", r[f"ikps_{t}"].strip(), seri, "klh_ikps"])
    print("IKPS > 100 dibuang:", buang)
    assert len(buang) == 3, buang
    ikps24 = {(r[0]): r[6] for r in rows if r[4] == "2024"}
    n_ikps = len(rows)
    for r in json.load(open(os.path.join(KLH, "portal_ikps_2024_komponen.json"), encoding="utf-8"))["data"]["details"]:
        if not r["no"].isdigit(): continue
        k = cari(SALAH_NAMA.get((r["kabkota"], r["ibukota"]), r["kabkota"]), r["provinsi"])
        if not k: gagal.append(("ikps24", r["kabkota"], r["provinsi"])); continue
        assert ikps24.get(k["kode"]) == r["nilai_ikps"].strip(), ("IKPS 2024 beda antardataset", k["kode"], r["nilai_ikps"])
        for kol, nm in KOMPONEN.items():
            if angka(r[kol]) is not None:
                rows.append([k["kode"], k["nama"], "kabkota", nm, "2024", "Tahun", r[kol].strip(), seri + ", komponen 2024", "klh_ikps_komponen"])
    tulis("ikps_kabkota", rows)
    for var, nama, satuan, cat in [
        ("klh_ikps", "Indeks Kinerja Pengelolaan Sampah (IKPS)", "Indeks (0-100)",
         "Nilai rapor kinerja pemda (kebijakan, SDM, sarana, anggaran, dst.), bukan kondisi sampah. Baris rata-rata kelompok kota (metropolitan/besar/sedang/kecil) tidak disimpan; nilai kosong dilewati. Tiga nilai 2020 > 100 dibuang (salah ketik sumber: Kab. Cirebon 327,01; Kep. Yapen 323,66; Pelalawan 145,32). Banyak kab punya nilai 2021 = 2022 persis (kemungkinan dibawa dari tahun sebelumnya di sumber)."),
        ("klh_ikps_komponen", "Komponen IKPS 2024 (9 aspek)", "Skor", "rincian = aspek penilaian; '-' di sumber dilewati. IKPS 2024 di dataset komponen sama dengan dataset 2020-2024 (dicek)."),
    ]:
        th = sorted({r[4] for r in rows if r[8] == var})
        kat.append(dict(kode="ikps_kabkota", nama=nama, var_id=var, judul_bps=nama, satuan=satuan, tingkat="kabkota",
                        tahun_awal=th[0], tahun_akhir=th[-1], jumlah_angka=str(sum(r[8] == var for r in rows)), seri=seri,
                        catatan="Sumber KemenLH (Ditjen PSLB3), bukan BPS. " + cat, url_tanpa_key=PORTAL + "/dataset?type=priority", diambil=HARI))

    # SIPSN 2024 (data terverifikasi; 315 kab/kota yang melapor). Disimpan angka pokok (ton/tahun); persen = turunan.
    seri = "SIPSN KemenLH 2024 via portal statistik.kemenlh.go.id (Jumlah dan Persentase Sampah Terkelola 2024)"
    rows, kosong = [], []
    for r in json.load(open(os.path.join(KLH, "portal_sipsn_terkelola_2024.json"), encoding="utf-8"))["data"]["details"]:
        k = cari(r["kabkota"], r["provinsi"])
        if not k: gagal.append(("sipsn2024", r["kabkota"], r["provinsi"])); continue
        tim, kur, tan, kel = (angka(r[c]) for c in ("timbulansampah", "pengurangansampah", "penanganansampah", "sampahterkelola"))
        if None not in (kur, tan, kel): assert abs(kur + tan - kel) <= 1, ("terkelola != pengurangan + penanganan", r)
        if tim and kel is not None: assert abs(kel / tim * 100 - angka(r["persentasesampahterkelola"])) <= 0.05, r
        kosong.append(r["kabkota"]) if None in (tim, kur, tan) else None
        for nm, v in [("Timbulan sampah (ton/tahun)", tim), ("Pengurangan sampah (ton/tahun)", kur), ("Penanganan sampah (ton/tahun)", tan)]:
            if v is None: continue
            rows.append([k["kode"], k["nama"], "kabkota", nm, "2024", "Tahun", format(v, "g"), seri, "sipsn_2024"])
    print("SIPSN 2024 dengan sel kosong:", kosong)
    tulis("sampah_sipsn2024_kabkota", rows)
    kat.append(dict(kode="sampah_sipsn2024_kabkota", nama="Timbulan, pengurangan, dan penanganan sampah per kab/kota 2024 (SIPSN)", var_id="sipsn_2024",
                    judul_bps="Jumlah dan Persentase Sampah Terkelola Secara Nasional Tahun 2024", satuan="Ton/tahun", tingkat="kabkota",
                    tahun_awal="2024", tahun_akhir="2024", jumlah_angka=str(len(rows)), seri=seri,
                    catatan="Sumber KemenLH (SIPSN), bukan BPS; hanya 315 kab/kota yang datanya terverifikasi. Sampah terkelola = pengurangan + penanganan; % terkelola = terkelola / timbulan (dicek sama dengan kolom persen sumber, selisih <= 0,05). Seri terpisah dari potret beranda SIPSN 2026 (sampah_sipsn_kabkota). Riwayat 2019-2023 per kab/kota tidak tersedia (SIPSN lama di menlhk.go.id mati, arsip Wayback tidak menyimpan tabelnya).",
                    url_tanpa_key=PORTAL + "/dataset?type=priority", diambil=HARI))

    # Bauran EBT ESDM: angka diketik dari laporan, dicek muncul di teks PDF
    pdf = os.path.join(DATA, "raw", "esdm", "lkj_ditjen_ebtke_2025.pdf")
    teks = re.sub(r"\s+", " ", " ".join(pymupdf.open(pdf)[i].get_text() for i in (53, 54)))
    rows = []
    for t, v in BAURAN.items():
        assert re.search(rf"{t}[^%]{{0,40}}{re.escape(v)}%|{re.escape(v)}%", teks), (t, v, "tidak ada di PDF")
        s = "ESDM, Laporan Kinerja Ditjen EBTKE 2025 (bauran energi primer)" + (" - prognosa akhir 2025" if t == "2025" else "")
        rows.append(["9999", "Indonesia", "nasional", "", t, "Tahun", v.replace(",", "."), s, "esdm_bauran_ebt"])
    tulis("bauran_ebt_esdm_nasional", rows)
    kat.append(dict(kode="bauran_ebt_esdm_nasional", nama="Porsi EBT dalam bauran energi primer nasional (ESDM)", var_id="esdm_bauran_ebt",
                    judul_bps="Porsi EBT dalam Bauran Energi Nasional", satuan="Persen", tingkat="nasional", tahun_awal="2021", tahun_akhir="2025",
                    jumlah_angka=str(len(rows)), seri="ESDM, Laporan Kinerja Ditjen EBTKE 2025",
                    catatan="Sumber ESDM, bukan BPS; hanya nasional. Angka 2021-2024 versi revisi ESDM (2021: 11,7; 2022: 11,9) beda dengan tabel BPS 1824 (12,16; 12,3), jadi seri terpisah dari energi_terbarukan_nasional dan tidak disambung. 2023 sempat diumumkan 13,1 (Jan 2024), direvisi 13,29. 2025 = prognosa. Diketik dari hal. PDF 54-55; skrip mengecek tiap angka ada di teks PDF.",
                    url_tanpa_key="https://esdm.go.id/assets/media/content/content-laporan-kinerja-ditjen-ebtke-tahun-2025.pdf", diambil=HARI))

    # Emisi GRK 2000-2024 (inventarisasi nasional). Total = jumlah lima sektor, jadi hanya sektor yang disimpan.
    seri = "KemenLH/BPLH, Emisi GRK Nasional Tahun 2000-2024 (rilis 2026-02-01)"
    SEKTOR = {"energi": "Energi", "ippu": "Proses industri dan penggunaan produk (IPPU)", "pertanian": "Pertanian",
              "folu": "Kehutanan dan penggunaan lahan lainnya (FOLU)", "limbah": "Limbah"}
    rows = []
    for r in json.load(open(os.path.join(KLH, "portal_emisi_grk_2000_2024.json"), encoding="utf-8"))["data"]["details"]:
        v = {k: angka(r[k]) for k in SEKTOR}
        assert abs(sum(v.values()) - angka(r["total"])) <= 0.05, ("total != jumlah sektor", r)
        rows += [["9999", "Indonesia", "nasional", SEKTOR[k], r["tahun"], "Tahun", str(x), seri, "klh_emisi_grk"] for k, x in v.items()]
    assert {r[4] for r in rows} == {str(t) for t in range(2000, 2025)}
    tulis("emisi_grk_klh_nasional", rows)
    kat.append(dict(kode="emisi_grk_klh_nasional", nama="Emisi gas rumah kaca nasional menurut sektor (inventarisasi KemenLH)", var_id="klh_emisi_grk",
                    judul_bps="Emisi GRK Nasional Tahun 2000 - 2024 (kt CO2e)", satuan="Ribu ton CO2e", tingkat="nasional", tahun_awal="2000", tahun_akhir="2024",
                    jumlah_angka=str(len(rows)), seri=seri,
                    catatan="Sumber KemenLH, bukan BPS; hanya nasional. Total = jumlah lima sektor (dicek sama dengan kolom total sumber). FOLU naik turun tajam antartahun. Neraca fisik BPS 2287 tidak memuat FOLU: totalnya hampir sama dengan total KemenLH tanpa FOLU (selisih < 0,2% di 2018, 2023, 2024), tetapi pembagian sektornya beda; jangan disambung.",
                    url_tanpa_key=PORTAL + "/dataset?type=statistic", diambil=HARI))

    if gagal:
        print("TIDAK COCOK:", len(gagal)); [print("  ", g) for g in gagal[:40]]; sys.exit(1)
    katalog(kat)
    print("IKPS:", n_ikps, "angka; katalog +", len(kat))


if __name__ == "__main__":
    main()
