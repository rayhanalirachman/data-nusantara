use crate::{data::*, indikator::{Isi, Kd, Sumber}, ukur};
use leptos::{html::Div, prelude::*};
use wasm_bindgen::{JsCast, JsValue};

const KEPALA: f64 = 42.0;
const BARIS: f64 = 32.0;
/// Di bawah lebar ini kolom peringkat dan nama wilayah mengecil (lihat style.css).
const SEMPIT: f64 = 700.0;

#[derive(Clone, Copy, PartialEq)]
enum Urut { Nama, Kolom(usize), Beda }

/// Satu kolom tabel: satu waktu, atau satu kategori pada satu waktu.
#[derive(Clone)]
struct Kolom { t: usize, v: &'static Angka, nama: String }

#[component]
pub fn Tabel(kd: Kd) -> impl IntoView {
    let k = kd.k;
    let kotak = NodeRef::<Div>::new();
    let besar = ukur(kotak);
    let (dari, sampai) = (RwSignal::new(None::<usize>), RwSignal::new(None::<usize>));
    let (urut, naik, hal) = (RwSignal::new(None::<Urut>), RwSignal::new(false), RwSignal::new(0usize));
    let kini = Memo::new(move |lama: Option<&(String, Tingkat)>| { // data berganti: pilihan waktu dan urutan lama tidak berlaku lagi
        let k = (kd.isi.get().map_or(String::new(), |i| format!("{}{}", i.s.id, i.d.map_or("", |d| &d.kode))), kd.tingkat.get());
        if lama.is_some_and(|l| *l != k) { dari.set(None); sampai.set(None); urut.set(None); naik.set(false); }
        k
    });
    Effect::new(move |_| { kini.track(); kd.cari.track(); kd.prov.track(); urut.track(); naik.track(); hal.set(0); });
    let rentang = move || kd.isi.get().map_or((0, 0), |i| i.rentang(kd.tingkat.get()));
    let rinci = move || kd.isi.get().is_some_and(|i| i.d.is_some());
    let batas = Memo::new(move |_| { let (lo, hi) = rentang(); let Some(i) = kd.isi.get() else { return (0, 0) };
        let b = sampai.get().filter(|t| (lo..=hi).contains(t)).unwrap_or_else(|| if rinci() { i.akhir(kd.tingkat.get()) } else { hi });
        // bawaannya: waktu terbaru sebanyak yang muat
        let l = besar.get().0;
        let muat = if l < SEMPIT { (((l - 186.0) / lebar(i)) as usize).clamp(1, 3) } else { (((l - 540.0) / lebar(i)) as usize).clamp(3, 60) };
        (dari.get().filter(|t| *t >= lo && *t <= b).unwrap_or((b + 1).saturating_sub(muat).max(lo)), b) });
    let kolom = Memo::new_with_compare(move |_| { let Some(i) = kd.isi.get() else { return vec![] }; let (a, b) = batas.get();
        if i.d.is_none() { let v = i.utama(0); return (a..=b).map(|t| Kolom { t, v, nama: i.s.waktu[t].clone() }).collect(); }
        i.total.map(|v| Kolom { t: b, v, nama: "Total".into() }).into_iter()
            .chain(i.lapis(kd.tingkat.get()).into_iter().map(|l| Kolom { t: b, v: l.v, nama: l.nama.into() })).collect::<Vec<_>>()
    }, |_, _| true);
    let selisih = move |i: Isi, w: u16| { let v = i.utama(0); let (a, b) = batas.get(); let p = k.pecah(v, w, &i.s.waktu).filter(|p| *p <= b).unwrap_or(0);
        let awal = (a.max(p)..b).find(|t| nilai(v, w, *t).is_some())?; Some((awal, nilai(v, w, b)? - nilai(v, w, awal)?)) };
    let urutan = move || urut.get().filter(|u| !matches!(u, Urut::Kolom(n) if *n >= kolom.with(Vec::len))).unwrap_or(Urut::Kolom(if rinci() { 0 } else { kolom.with(|c| c.len().saturating_sub(1)) }));
    // (peringkat, wilayah); peringkat dihitung sebelum pencarian nama
    let baris = Memo::new(move |_| { let Some(i) = kd.isi.get() else { return vec![] };
        let u = urutan(); let kol = kolom.get(); let v = i.utama(0);
        let nil = |w: u16| match u { Urut::Nama => None, Urut::Kolom(n) => kol.get(n).and_then(|c| nilai(c.v, w, c.t)), Urut::Beda => selisih(i, w).map(|x| x.1) };
        let mut a: Vec<(u16, Option<f64>)> = kd.wilayah().into_iter().filter(|w| v.contains_key(w) || kol.iter().any(|c| c.v.contains_key(w))).map(|w| (w, nil(w))).collect();
        let nilai_urut: Vec<f64> = a.iter().filter_map(|x| x.1).collect();
        if u == Urut::Nama { a.sort_by_key(|x| k.nama(x.0)); if naik.get() { a.reverse(); } }
        else { a.sort_by(|x, y| match (x.1, y.1) { (Some(x), Some(y)) => if naik.get() { x.total_cmp(&y) } else { y.total_cmp(&x) }, (x, y) => y.is_some().cmp(&x.is_some()) }); }
        a.into_iter().filter(|x| kd.cocok_cari(x.0)).map(|(w, x)| (x.map(|x| peringkat(&nilai_urut, x)), w)).collect::<Vec<_>>() });
    // baris acuan yang selalu tampil: Indonesia, dan provinsinya kalau sedang disaring
    let acuan = move || { let Some(i) = kd.isi.get() else { return vec![] }; let v = i.utama(0); [Some(NAS), kd.prov.get()].into_iter().flatten().filter(|w| v.contains_key(w)).collect::<Vec<_>>() };
    let per = move || (((besar.get().1 - KEPALA - if rinci() { 12.0 } else { 0.0 }) / BARIS) as usize).saturating_sub(acuan().len()).max(5);
    let halaman = move || baris.with(Vec::len).div_ceil(per()).max(1);
    let hal_kini = move || hal.get().min(halaman() - 1);
    let klik = move |u: Urut| if urutan() == u { naik.update(|n| *n = !*n) } else { naik.set(false); urut.set(Some(u)) };
    let arah = move |u: Urut| move || if urutan() == u { if naik.get() != (u == Urut::Nama) { "ascending" } else { "descending" } } else { "none" };
    let sel = move |i: Isi, w: u16, r: Option<usize>, tetap: bool| {
        let turun = !tetap && kd.tingkat.get() == Tingkat::Prov && kd.ind.tingkat().contains(&Tingkat::Kab);
        let nama = k.nama(w);
        let v = i.utama(0);
        let (a, b) = batas.get();
        view! { <tr class:acuan=tetap><td class="redup">{r}</td><td class="wil" title=nama>
            {if turun { view! { <button type="button" class="nama" on:click=move |_| kd.ke_provinsi(w)>{nama}</button> }.into_any() } else { view! { <span>{nama}</span> }.into_any() }}
            {(!tetap && kd.tingkat.get() == Tingkat::Kab && kd.prov.get().is_none()).then(|| view! { <small>" "{k.induk(w)}</small> })}</td>
            {kolom.get().into_iter().map(|c| view! { <td class="n">{atau_strip(nilai(c.v, w, c.t), i.s.dec)}</td> }).collect_view()}
            {i.d.is_none().then(|| { let d = selisih(i, w); view! { <td><svg aria-hidden="true" class="tren" width="66" height="22" viewBox="0 0 66 22" fill="none"><path d=tren(v, w, a, b, k.pecah(v, w, &i.s.waktu))/></svg></td>
                <td class="n" title=d.map(|d| format!("Dihitung dari {}", i.s.waktu[d.0]))>{d.map_or("–".into(), |d| beda(d.1, i.s.dec))}</td> } })}</tr> }
    };
    let pilih_waktu = move |label: &'static str, nilai: Signal<usize>, atur: RwSignal<Option<usize>>| view! { <select aria-label=label on:change=move |e| atur.set(event_target_value(&e).parse().ok())>
        {move || { let (lo, hi) = rentang(); let i = kd.isi.get(); (lo..=hi).rev().filter_map(|t| { let n = i?.s.waktu.get(t)?; Some(view! { <option value=t.to_string() selected=move || nilai.get() == t>{n.as_str()}</option> }) }).collect_view() }}</select> };
    view! { <div class="waktu-tabel">{move || if rinci() { "Waktu" } else { "Dari" }}
            {move || (!rinci()).then(|| view! { {pilih_waktu("Dari waktu", Signal::derive(move || batas.get().0), dari)}"sampai" })}
            {pilih_waktu("Sampai waktu", Signal::derive(move || batas.get().1), sampai)}</div>
        <div class="grid geser" node_ref=kotak>{move || kd.isi.get().map(|i| { let kol = kolom.get(); let r = i.d.is_some(); let min = if besar.get().0 < SEMPIT { 186.0 } else { 84.0 + 230.0 } + kol.len() as f64 * if r { lebar(i).max(116.0) } else { lebar(i) } + if r { 0.0 } else { 220.0 };
            view! { <table class="t" class:rinci=r aria-label=kd.ind.nama.as_str() style:min-width=format!("{min}px")><thead><tr><th scope="col" class="per">"Peringkat"</th>
                <th scope="col" class="wil" aria-sort=arah(Urut::Nama)><button type="button" on:click=move |_| klik(Urut::Nama)>{kd.tingkat.get().nama()}</button></th>
                {kol.into_iter().enumerate().map(|(n, c)| view! { <th scope="col" class="n" aria-sort=arah(Urut::Kolom(n)) title=c.nama.clone()><button type="button" on:click=move |_| klik(Urut::Kolom(n))>{c.nama.clone()}</button></th> }).collect_view()}
                {(!r).then(|| view! { <th scope="col" class="ktren">"Tren"</th><th scope="col" class="n kbeda" aria-sort=arah(Urut::Beda)><button type="button" on:click=move |_| klik(Urut::Beda)>"Sejak "{i.s.waktu[batas.get().0].as_str()}</button></th> })}</tr></thead>
                <tbody>{move || acuan().into_iter().map(|w| sel(i, w, None, true)).collect_view()}
                {move || baris.get().into_iter().skip(hal_kini() * per()).take(per()).map(|(r, w)| sel(i, w, r, false)).collect_view()}</tbody></table> } })}
            {move || baris.with(Vec::is_empty).then(|| view! { <p>"Tidak ada wilayah dengan nama itu di tingkat ini."</p> })}</div>
        <footer><span class="sumber"><Sumber kd/></span><span class="lembar">{move || { let n = baris.with(Vec::len); let a = hal_kini() * per(); format!("{}–{} dari {n}", (a + 1).min(n), (a + per()).min(n)) }}
            <button type="button" class="lunak" aria-label="Halaman sebelumnya" disabled=move || hal_kini() == 0 on:click=move |_| hal.set(hal_kini().saturating_sub(1))>"←"</button>
            <button type="button" class="lunak" aria-label="Halaman berikutnya" disabled=move || { hal_kini() + 1 >= halaman() } on:click=move |_| hal.set(hal_kini() + 1)>"→"</button></span></footer> }
}

/// Lebar satu kolom angka, dari angka terpanjangnya (Indonesia hampir selalu yang terpanjang).
fn lebar(i: Isi) -> f64 {
    let n = i.utama(0).values().flat_map(|a| a.iter().rev().take(12).flatten()).fold(0.0f64, |m, v| m.max(v.abs()));
    let l = i.s.waktu.last().map_or(4, |w| w.chars().count());
    (angka(n, i.s.dec).chars().count().max(l) as f64 * 8.2 + 16.0).max(62.0)
}

fn tren(v: &Angka, w: u16, a: usize, b: usize, pecah: Option<usize>) -> String {
    let ada: Vec<(usize, f64)> = (a..=b).filter_map(|t| Some((t, nilai(v, w, t)?))).collect();
    let (lo, hi) = ada.iter().fold((f64::MAX, f64::MIN), |(l, h), x| (l.min(x.1), h.max(x.1)));
    let (mut s, mut lalu) = (String::new(), None);
    for (t, x) in ada {
        let px = 3.0 + (t - a) as f64 / (b - a).max(1) as f64 * 60.0;
        let py = if hi > lo { 19.0 - (x - lo) / (hi - lo) * 16.0 } else { 11.0 };
        s += &format!("{}{px:.1} {py:.1}", if lalu.is_none_or(|l| l + 1 != t) || pecah == Some(t) { 'M' } else { 'L' });
        lalu = Some(t);
    }
    s
}

/// Satu berkas angka: pilihan datanya, rinciannya (kalau ada), dan isinya per kategori.
type Berkas = (&'static Seri, Option<&'static Dim>, &'static Vec<Angka>);

/// "Feb 2021" berisi dua variabel: tahun dan periode.
fn pisah_waktu(w: &str) -> (&str, &'static str) {
    let Some((p, tahun)) = w.split_once(' ') else { return (w, "Tahunan") };
    const P: [(&str, &str); 16] = [("Jan", "Januari"), ("Feb", "Februari"), ("Mar", "Maret"), ("Apr", "April"), ("Mei", "Mei"), ("Jun", "Juni"), ("Jul", "Juli"), ("Agu", "Agustus"), ("Sep", "September"),
        ("Okt", "Oktober"), ("Nov", "November"), ("Des", "Desember"), ("T1", "Triwulan 1"), ("T2", "Triwulan 2"), ("T3", "Triwulan 3"), ("T4", "Triwulan 4")];
    (tahun, P.iter().find(|x| x.0 == p).unwrap_or_else(|| panic!("periode tidak dikenal: {w}")).1)
}
fn kolom_rincian(d: &Dim) -> String { if d.nama == "Rincian" { "kategori".into() } else { d.nama.to_lowercase().replace(' ', "_") } }

/// Semua angka satu indikator dalam bentuk tidy: satu kolom satu variabel, satu baris satu angka.
fn csv(k: &Katalog, berkas: &[Berkas]) -> String {
    let mut rincian: Vec<String> = vec![];
    for d in berkas.iter().filter_map(|b| b.1) { let n = kolom_rincian(d); if !rincian.contains(&n) { rincian.push(n); } }
    let mut s = String::from("\u{feff}kode,wilayah,tingkat,provinsi,tahun,periode");
    for r in &rincian { s += ","; s += r; }
    s += ",data,nilai,satuan,sumber\r\n";
    let nama_kat = |d: Option<&'static Dim>, n: usize| d.map_or("Total", |d| d.kat[n].1.as_str());
    for (seri, d, isi) in berkas {
        let ekor = [&seri.nama, &seri.satuan, &seri.sumber_teks()].map(|x| csv_sel(x));
        let waktu: Vec<_> = seri.waktu.iter().map(|w| pisah_waktu(w)).collect();
        // tabel kab/kota BPS kadang memuat baris provinsi dari seri lain: dilewati kalau tingkat itu punya tabel utama sendiri
        let titipan = |t: Tingkat| !seri.urut.contains_key(&t) && berkas.iter().any(|b| (b.0.nama == seri.nama || b.0.nama.starts_with(&format!("{},", seri.nama))) && b.0.satuan == seri.satuan && b.0.urut.contains_key(&t));
        for (n, angka) in isi.iter().enumerate() {
            let kat = nama_kat(*d, n);
            let kolom_kat: String = rincian.iter().map(|r| format!(",{}", if d.is_some_and(|d| kolom_rincian(d) == *r) { csv_sel(kat) } else { "Total".into() })).collect();
            for (w, v) in angka {
                let t = Tingkat::dari(*w);
                if titipan(t) { continue; }
                let awal = format!("{w},{},{},{}", csv_sel(k.nama(*w)), t.nama().to_lowercase(), if t == Tingkat::Nas { String::new() } else { csv_sel(k.nama(w / 100 * 100)) });
                for (i, x) in v.iter().enumerate() {
                    let Some(x) = x else { continue };
                    s += &format!("{awal},{},{}{kolom_kat},{},{x},{},{}\r\n", waktu[i].0, waktu[i].1, ekor[0], ekor[1], ekor[2]);
                }
            }
        }
    }
    s
}

fn simpan(nama: &str, isi: &str) -> Result<(), JsValue> {
    let o = web_sys::BlobPropertyBag::new();
    o.set_type("text/csv;charset=utf-8");
    let url = web_sys::Url::create_object_url_with_blob(&web_sys::Blob::new_with_u8_array_sequence_and_options(&js_sys::Array::of1(&js_sys::Uint8Array::from(isi.as_bytes()).into()), &o)?)?;
    let a: web_sys::HtmlAnchorElement = document().create_element("a")?.unchecked_into();
    a.set_href(&url);
    a.set_download(nama);
    a.click();
    set_timeout(move || { let _ = web_sys::Url::revoke_object_url(&url); }, std::time::Duration::from_secs(60));
    Ok(())
}

/// Mengunduh seluruh isi indikator, bukan hanya yang sedang tampil.
#[component]
pub fn Unduh(kd: Kd) -> impl IntoView {
    let teks = RwSignal::new("Unduh CSV");
    let klik = move |_| {
        teks.set("Menyiapkan…");
        leptos::task::spawn_local(async move {
            let daftar = kd.ind.set.iter().flat_map(|s| s.total.then_some((s, None)).into_iter().chain(s.dim.iter().map(move |d| (s, Some(d)))));
            let hasil = futures::future::try_join_all(daftar.map(|(s, d)| async move {
                Ok::<Berkas, String>((s, d, ambil_angka(&d.map_or(s.id.clone(), |d| format!("{}.{}", s.id, d.kode))).await?))
            })).await;
            let beres = hasil.is_ok_and(|b| simpan(&format!("{}.csv", kd.ind.kode), &csv(kd.k, &b)).is_ok());
            teks.try_set(if beres { "Unduh CSV" } else { "Gagal, coba lagi" });
        });
    };
    view! { <button type="button" class="hitam" title="Semua data indikator ini: semua tingkat, waktu, dan rincian" disabled=move || teks.get() == "Menyiapkan…" on:click=klik>{teks}</button> }
}

#[cfg(test)]
mod uji {
    use super::*;
    /// Semua indikator: CSV berisi, dan yang tidak ikut hanya baris titipan.
    #[test]
    fn csv_tidy_dan_lengkap() {
        let baca = |f: &str| std::fs::read_to_string(format!("data/{f}")).unwrap();
        let k: &'static Katalog = Box::leak(Box::new(serde_json::from_str(&baca("katalog.json")).unwrap()));
        let mut hilang = 0;
        for i in &k.indikator {
            let b: Vec<Berkas> = i.set.iter().flat_map(|s| s.total.then_some((s, None)).into_iter().chain(s.dim.iter().map(move |d| (s, Some(d))))).map(|(s, d)| {
                let f = d.map_or(s.id.clone(), |d| format!("{}.{}", s.id, d.kode));
                let a: &'static Vec<Angka> = Box::leak(Box::new(serde_json::from_str(&baca(&format!("s/{f}.json"))).unwrap()));
                (s, d, a) }).collect();
            let ada: usize = b.iter().flat_map(|b| b.2).flat_map(|a| a.values()).map(|v| v.iter().flatten().count()).sum();
            let s = csv(k, &b);
            if let Ok(d) = std::env::var("SIMPAN_CSV") { std::fs::write(format!("{d}/{}.csv", i.kode), &s).unwrap(); }
            let n = s.lines().count() - 1;
            assert!(n > 0 && n <= ada, "{}", i.kode);
            hilang += ada - n;
        }
        assert!(hilang < 5100, "{hilang} angka tidak ikut");
        assert_eq!(pisah_waktu("Feb 2021"), ("2021", "Februari"));
        assert_eq!(pisah_waktu("T3 2020"), ("2020", "Triwulan 3"));
        assert_eq!(pisah_waktu("2020"), ("2020", "Tahunan"));
    }
}
