-- Tampilan siap pakai. Angka turunan dihitung saat diminta, tidak disimpan.
CREATE VIEW data AS
  SELECT s.indikator, n.wilayah, w.nama AS nama_wilayah, w.tingkat, n.tahun, n.periode, n.daerah, n.jenis_kelamin, n.umur, n.kategori,
         n.nilai, s.satuan, s.id AS seri_id, s.nama AS seri, s.metode, s.sumber
  FROM nilai n JOIN seri s ON s.id = n.seri_id JOIN wilayah w ON w.kode = n.wilayah WHERE n.janggal IS NULL;

-- Kabupaten yang PDRB-nya baru terpisah setelah 2010. Induk dicocokkan dari turunnya PDRB induk pada tahun itu.
INSERT INTO pemekaran
  WITH awal AS (SELECT wilayah, min(tahun) AS tahun FROM data WHERE seri_id = (SELECT id FROM seri WHERE berkas = 'pdrb_kabkota_tahunan_adhk') GROUP BY 1 HAVING min(tahun) > 2010)
  SELECT i.kode, a.kode, awal.tahun FROM (VALUES ('Lampung Barat','Pesisir Barat'), ('Kolaka','Kolaka Timur'), ('Konawe','Konawe Kepulauan'), ('Muna','Muna Barat'),
    ('Buton','Buton Tengah'), ('Buton','Buton Selatan'), ('Mamuju','Mamuju Tengah'), ('Manokwari','Manokwari Selatan'), ('Manokwari','Pegunungan Arfak')) p(induk, anak)
  JOIN wilayah i ON i.nama = p.induk AND i.tingkat = 'kabkota' JOIN wilayah a ON a.nama = p.anak JOIN awal ON awal.wilayah = a.kode;

CREATE VIEW turunan AS
WITH pdrb AS (SELECT s.berkas, d.* FROM data d JOIN seri s ON s.id = d.seri_id WHERE d.indikator IN ('pdrb_pengeluaran', 'pdrb_lapangan_usaha')),
total AS (SELECT * FROM pdrb WHERE kategori = 'Total' AND periode = 'TH'
          AND berkas IN ('pdrb_kabkota_tahunan_adhk', 'pdrb_kabkota_tahunan_adhb', 'pdrb_pengeluaran_adhk', 'pdrb_pengeluaran_adhb', 'pdb_pengeluaran_nasional')),
orang AS (SELECT wilayah, tahun, nilai FROM data WHERE indikator = 'penduduk' AND jenis_kelamin = 'Total' AND umur = 'Total'
          AND NOT wilayah IN ('9100', '9400')),                        -- provinsi Papua di tabel penduduk = wilayah lama
padi AS (SELECT wilayah, tahun, sum(nilai) FILTER (indikator = 'padi_produksi') AS ton, sum(nilai) FILTER (indikator = 'padi_luas') AS ha FROM data WHERE indikator IN ('padi_produksi', 'padi_luas') GROUP BY ALL)
-- pertumbuhan ekonomi, tanpa tahun pemekaran
SELECT 'pertumbuhan_ekonomi' AS indikator, a.wilayah, a.tahun, a.periode, 100 * (a.nilai / b.nilai - 1) AS nilai, 'Persen' AS satuan
  FROM total a JOIN total b ON b.wilayah = a.wilayah AND b.tahun = a.tahun - 1 AND b.seri_id = a.seri_id
  WHERE a.satuan LIKE '%konstan%' AND NOT EXISTS (FROM pemekaran p WHERE p.induk = a.wilayah AND p.tahun = a.tahun) AND NOT (a.wilayah IN ('9100', '9400') AND a.tahun = 2024)
UNION ALL -- kab/kota saja; provinsi dan nasional ada di indikator pdrb_per_kapita
SELECT 'pdrb_per_kapita', t.wilayah, t.tahun, 'TH', t.nilai * 1e6 / o.nilai, 'Ribu rupiah, harga berlaku'
  FROM total t JOIN orang o USING (wilayah, tahun) WHERE t.berkas = 'pdrb_kabkota_tahunan_adhb'
UNION ALL -- inflasi tahunan provinsi
SELECT 'inflasi', a.wilayah, a.tahun, a.periode, 100 * (a.nilai / b.nilai - 1), 'Persen'
  FROM data a JOIN data b ON b.wilayah = a.wilayah AND b.tahun = a.tahun - 1 AND b.periode = a.periode AND b.seri_id = a.seri_id WHERE a.indikator = 'ihk'
UNION ALL
SELECT 'padi_hasil', wilayah, tahun, 'TH', 10 * ton / ha, 'Kuintal per hektar' FROM padi WHERE ha > 0
UNION ALL -- porsi industri pengolahan: provinsi, nasional, dan kab/kota (triwulanan, mulai 2026)
SELECT 'porsi_industri', c.wilayah, c.tahun, c.periode, 100 * c.nilai / t.nilai, 'Persen dari PDRB'
  FROM pdrb c JOIN pdrb t ON t.seri_id = c.seri_id AND t.wilayah = c.wilayah AND t.tahun = c.tahun AND t.periode = c.periode AND t.kategori = 'Total'
  WHERE c.indikator = 'pdrb_lapangan_usaha' AND regexp_matches(c.kategori, '^C\.? Industri Pengolahan$') AND c.satuan LIKE '%berlaku%'
UNION ALL -- provinsi dan nasional saja: sektor industri di tabel kab/kota mencakup tambang, listrik, air, konstruksi
SELECT 'porsi_pekerja_industri', c.wilayah, c.tahun, c.periode, 100 * c.nilai / t.nilai, 'Persen dari penduduk bekerja'
  FROM data c JOIN data t ON t.seri_id = c.seri_id AND t.wilayah = c.wilayah AND t.tahun = c.tahun AND t.periode = c.periode AND t.kategori = 'Total'
  WHERE c.indikator = 'pekerja_sektor' AND c.kategori = 'C Industri Pengolahan'
UNION ALL
SELECT 'masak_bersih', wilayah, tahun, periode, sum(nilai), 'Persen' FROM data WHERE indikator = 'bahan_bakar_masak' AND kategori IN ('Gas/Elpiji', 'Listrik') GROUP BY ALL
UNION ALL
SELECT 'listrik_per_kapita', l.wilayah, l.tahun, 'TH', l.nilai * 1e6 / o.nilai, 'kWh per orang' FROM data l JOIN orang o USING (wilayah, tahun) WHERE l.indikator = 'listrik_distribusi';
