//! Bentuk data, pengambilan berkas, dan hitungan yang tidak butuh browser.
use serde::{de::DeserializeOwned, Deserialize};
use std::{cell::RefCell, collections::{BTreeMap, HashMap}};
use wasm_bindgen::JsCast;
use wasm_bindgen_futures::JsFuture;

pub const NAS: u16 = 9999;
pub type Angka = BTreeMap<u16, Vec<Option<f64>>>;

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Tingkat { Nas, Prov, Kab }

impl Tingkat {
    pub const SEMUA: [Tingkat; 3] = [Tingkat::Nas, Tingkat::Prov, Tingkat::Kab];
    pub fn dari(k: u16) -> Self { if k == NAS { Self::Nas } else if k.is_multiple_of(100) { Self::Prov } else { Self::Kab } }
    pub fn kode(self) -> &'static str { ["nas", "prov", "kab"][self as usize] }
    pub fn nama(self) -> &'static str { ["Nasional", "Provinsi", "Kabupaten/kota"][self as usize] }
}

type Rentang = BTreeMap<Tingkat, (usize, usize)>;

#[derive(Deserialize)]
pub struct Katalog { pub wilayah: BTreeMap<u16, String>, pub pecah: Vec<(u16, u16, u16)>, pub tujuan: Vec<Tujuan>, pub indikator: Vec<Indikator> }
#[derive(Deserialize)]
pub struct Tujuan { pub no: String, pub nama: String, pub tanya: String, pub w: String, pub muda: String, pub teks: String, pub gambar: String, pub isi: Vec<usize> }
#[derive(Deserialize)]
pub struct Indikator { pub kode: String, pub nama: String, pub ket: String, pub catatan: String, pub arah: i8, pub set: Vec<Seri> }
#[derive(Deserialize)]
pub struct Seri { pub id: String, pub nama: String, pub satuan: String, pub dec: usize, pub sumber: String, pub tabel: String, pub tautan: Vec<(String, String)>, pub diambil: String, pub total: bool, pub waktu: Vec<String>, pub dim: Vec<Dim>, pub rentang: Rentang, pub urut: BTreeMap<Tingkat, usize>, pub acuan: Option<Acuan> }
/// Angka Indonesia dari tabel lain, untuk tabel kab/kota yang tidak memuatnya.
#[derive(Deserialize)]
pub struct Acuan { pub tabel: String, pub nilai: Vec<Option<f64>> }
#[derive(Deserialize)]
pub struct Dim { pub kode: String, pub nama: String, pub kat: Vec<(String, String)>, pub habis: bool, pub rentang: Rentang }
#[derive(Deserialize)]
pub struct Geo { pub kab: BTreeMap<u16, String>, pub batas: String, pub kotak: BTreeMap<u16, [i32; 4]>, #[serde(skip)] pub prov: BTreeMap<u16, String>, #[serde(skip)] pub semua: String }

impl Katalog {
    pub fn nama(&self, k: u16) -> &str { self.wilayah.get(&k).map_or("", String::as_str) }
    pub fn tingkat(&self, t: Tingkat) -> impl Iterator<Item = u16> + '_ { self.wilayah.keys().copied().filter(move |k| Tingkat::dari(*k) == t) }
    /// Waktu ketika sebagian wilayah ini lepas jadi wilayah baru: sebelum dan sesudahnya bukan daerah yang sama.
    /// Wilayah baru yang baru punya angka lebih dari empat tahun sesudahnya cuma datanya yang kosong, bukan baru pecah.
    pub fn pecah(&self, v: &Angka, k: u16, waktu: &[String]) -> Option<usize> {
        self.pecah.iter().filter(|p| p.0 == k).filter_map(|p| v.get(&p.1)?.iter().position(Option::is_some).filter(|i| *i > 0 && tahun(&waktu[*i]) <= p.2 + 4)).min()
    }
    pub fn induk(&self, k: u16) -> &str { if Tingkat::dari(k) == Tingkat::Kab { self.nama(k / 100 * 100) } else { "" } }
}

impl Seri {
    pub fn sumber_teks(&self) -> String {
        format!("{}{}{}", self.sumber, if self.tabel.is_empty() { String::new() } else { format!(", tabel {}", self.tabel) }, if self.diambil.is_empty() { String::new() } else { format!(" (diambil {})", self.diambil) })
    }
}

impl Indikator {
    pub fn tingkat(&self) -> Vec<Tingkat> { Tingkat::SEMUA.into_iter().filter(|t| self.set.iter().any(|s| s.urut.contains_key(t))).collect() }
    /// Pilihan data untuk satu tingkat, yang utama dulu.
    pub fn pilihan(&self, t: Tingkat) -> Vec<usize> {
        let mut a: Vec<_> = (0..self.set.len()).filter(|i| self.set[*i].urut.contains_key(&t)).collect();
        a.sort_by_key(|i| self.set[*i].urut[&t]);
        a
    }
    pub fn tahun(&self) -> String {
        let t: Vec<&str> = self.set.iter().flat_map(|s| s.waktu.iter().map(|w| &w[w.len() - 4..])).collect();
        let (a, b) = (t.iter().min().unwrap_or(&""), t.iter().max().unwrap_or(&""));
        if a == b { a.to_string() } else { format!("{a}–{b}") }
    }
    pub fn cocok(&self, cari: &str, tambahan: &str) -> bool {
        let isi = format!("{} {} {tambahan}", self.nama, self.ket).to_lowercase();
        cari.to_lowercase().split_whitespace().all(|w| isi.contains(w))
    }
}

pub fn tahun(waktu: &str) -> u16 { waktu[waktu.len() - 4..].parse().unwrap_or(0) }
pub fn nilai(v: &Angka, k: u16, t: usize) -> Option<f64> { v.get(&k)?.get(t).copied().flatten() }

/// Ejaan angka Indonesia: 1.234,5
pub fn angka(v: f64, dec: usize) -> String {
    let s = format!("{:.*}", dec, v.abs());
    let (bulat, pecahan) = s.split_once('.').unwrap_or((&s, ""));
    let mut h = String::new();
    if v < 0.0 && s.bytes().any(|c| (b'1'..=b'9').contains(&c)) { h.push('−'); }
    for (i, c) in bulat.chars().enumerate() {
        if i > 0 && (bulat.len() - i) % 3 == 0 { h.push('.'); }
        h.push(c);
    }
    if !pecahan.is_empty() { h.push(','); h.push_str(pecahan); }
    h
}
pub fn atau_strip(v: Option<f64>, dec: usize) -> String { v.map_or("–".into(), |v| angka(v, dec)) }
pub fn beda(v: f64, dec: usize) -> String { format!("{}{}", if v > 0.0 { "+" } else { "" }, angka(v, dec)) }

/// Batas kelompok warna: jumlah wilayah tiap kelompok kira-kira sama. Nilai kembar menyatukan kelompok.
pub fn batas_kelas(urut: &[f64]) -> Vec<f64> {
    let mut b: Vec<f64> = if urut.is_empty() { vec![] } else { (1..5).map(|i| urut[i * urut.len() / 5]).filter(|x| *x > urut[0]).collect() };
    b.dedup();
    b
}
pub fn peringkat(urut: &[f64], v: f64) -> usize { 1 + urut.iter().filter(|x| **x > v).count() }

/// Langkah garis bantu yang enak dibaca: 1, 2, 5, 10 kali pangkat sepuluh.
pub fn garis_bantu(lo: f64, hi: f64) -> (f64, Vec<f64>) {
    let mentah = (hi - lo) / 5.0;
    let p = 10f64.powf(mentah.log10().floor());
    let langkah = [1.0, 2.0, 5.0, 10.0].into_iter().map(|m| m * p).find(|x| *x >= mentah * 0.999).unwrap_or(p);
    let awal = (lo / langkah).ceil() as i64;
    let akhir = (hi / langkah).floor() as i64;
    (langkah, (awal..=akhir).map(|i| i as f64 * langkah).collect())
}

/// Waktu terakhir yang wilayahnya cukup lengkap (paling sedikit separuh dari waktu terlengkap).
pub fn waktu_utama(v: &Angka, t: Tingkat, (lo, hi): (usize, usize)) -> usize {
    let n: Vec<usize> = (lo..=hi).map(|i| v.iter().filter(|(k, a)| Tingkat::dari(**k) == t && a.get(i).copied().flatten().is_some()).count()).collect();
    let penuh = n.iter().max().copied().unwrap_or(0);
    lo + n.iter().rposition(|x| *x > 0 && x * 2 >= penuh).unwrap_or(hi - lo)
}

pub fn csv_sel(s: &str) -> String { if s.contains([',', '"', '\n']) { format!("\"{}\"", s.replace('"', "\"\"")) } else { s.into() } }

async fn unduh(url: &str) -> Result<String, String> {
    let gagal = |_| format!("Gagal mengambil {url}");
    let r: web_sys::Response = JsFuture::from(web_sys::window().unwrap().fetch_with_str(url)).await.map_err(gagal)?.unchecked_into();
    if !r.ok() { return Err(format!("Gagal mengambil {url} ({})", r.status())); }
    JsFuture::from(r.text().map_err(gagal)?).await.map_err(gagal)?.as_string().ok_or_else(|| url.into())
}
/// Hasilnya sengaja hidup selama halaman terbuka: berkas yang sama tidak diunduh dan dibaca dua kali.
pub async fn ambil<T: DeserializeOwned + 'static>(url: &str) -> Result<&'static T, String> {
    serde_json::from_str(&unduh(url).await?).map(|t| &*Box::leak(Box::new(t))).map_err(|e| format!("{url}: {e}"))
}

thread_local! {
    static SIMPAN: RefCell<HashMap<String, &'static Vec<Angka>>> = RefCell::default();
    static GEO: RefCell<Option<&'static Geo>> = const { RefCell::new(None) };
}
pub async fn ambil_angka(id: &str) -> Result<&'static Vec<Angka>, String> {
    if let Some(a) = SIMPAN.with_borrow(|s| s.get(id).copied()) { return Ok(a); }
    let a = ambil(&format!("data/s/{id}.json")).await?;
    SIMPAN.with_borrow_mut(|s| s.insert(id.into(), a));
    Ok(a)
}
pub async fn ambil_geo() -> Result<&'static Geo, String> {
    if let Some(g) = GEO.with_borrow(|g| *g) { return Ok(g); }
    let mut g: Geo = serde_json::from_str(&unduh("data/peta.json").await?).map_err(|e| e.to_string())?;
    for (k, d) in &g.kab { g.prov.entry(k / 100 * 100).or_default().push_str(d); }
    g.semua = g.prov.values().map(String::as_str).collect();
    let g: &'static Geo = Box::leak(Box::new(g));
    GEO.with_borrow_mut(|s| *s = Some(g));
    Ok(g)
}

#[cfg(test)]
mod uji {
    use super::*;
    #[test]
    fn ejaan_angka() {
        assert_eq!(angka(1234567.891, 2), "1.234.567,89");
        assert_eq!(angka(-0.004, 2), "0,00");
        assert_eq!(angka(-1234.0, 0), "−1.234");
        assert_eq!(angka(999.0, 0), "999");
        assert_eq!(csv_sel("a,\"b\""), "\"a,\"\"b\"\"\"");
    }
    #[test]
    fn kelas_dan_garis() {
        assert_eq!(batas_kelas(&(0..10).map(f64::from).collect::<Vec<_>>()), [2.0, 4.0, 6.0, 8.0]);
        assert_eq!(batas_kelas(&[0.0, 0.0, 0.0, 0.0, 5.0]), [5.0]);
        assert!(batas_kelas(&[3.0; 7]).is_empty() && batas_kelas(&[]).is_empty());
        assert_eq!(peringkat(&[1.0, 2.0, 2.0, 5.0], 2.0), 2);
        assert_eq!(garis_bantu(0.0, 30.0), (10.0, vec![0.0, 10.0, 20.0, 30.0]));
    }
    #[test]
    fn semua_berkas_terbaca() {
        let baca = |f: &str| std::fs::read_to_string(format!("data/{f}")).unwrap();
        let k: Katalog = serde_json::from_str(&baca("katalog.json")).unwrap();
        let _: Geo = serde_json::from_str(&baca("peta.json")).unwrap();
        assert_eq!(k.tingkat(Tingkat::Kab).count(), 514);
        assert_eq!(k.tingkat(Tingkat::Prov).count(), 38);
        for s in k.indikator.iter().flat_map(|i| &i.set) {
            let berkas = s.total.then(|| (s.id.clone(), 1)).into_iter().chain(s.dim.iter().map(|d| (format!("{}.{}", s.id, d.kode), d.kat.len())));
            for (f, n) in berkas {
                let a: Vec<Angka> = serde_json::from_str(&baca(&format!("s/{f}.json"))).unwrap();
                assert_eq!(a.len(), n, "{f}");
                assert!(a.iter().flat_map(|a| a.values()).all(|x| x.len() == s.waktu.len()), "{f}");
                assert!(a.iter().flat_map(|a| a.keys()).all(|w| k.wilayah.contains_key(w)), "{f}");
            }
        }
        // Papua pecah di 2022-an: garisnya harus putus
        let mut v = Angka::new();
        v.insert(9400, vec![Some(1.0); 3]);
        v.insert(9500, vec![None, None, Some(1.0)]);
        let w = |a: [&str; 3]| a.map(String::from);
        assert_eq!(k.pecah(&v, 9400, &w(["2022", "2023", "Mar 2024"])), Some(2));
        assert_eq!(k.pecah(&v, 9400, &w(["2028", "2029", "2030"])), None); // terlalu lama sesudah pecah: datanya saja yang kosong
        assert_eq!(k.pecah(&v, 3100, &w(["2022", "2023", "2024"])), None);
        assert_eq!(waktu_utama(&v, Tingkat::Prov, (0, 2)), 2);
    }
}
