//! Tab Overview: posisi terakhir tiap wilayah per pulau, dan siapa yang paling banyak berubah.
use crate::{data::*, indikator::{tombol, Isi, Kd, Sumber}, ukur};
use leptos::{ev, html::Div, prelude::*};
use std::{cmp::Ordering, collections::BTreeMap};
use wasm_bindgen::JsCast;

const PULAU: [&str; 7] = ["Sumatera", "Jawa", "Bali, Nusra", "Kalimantan", "Sulawesi", "Maluku", "Papua"];
const BAIK: &str = "#00794F";
const BURUK: &str = "#F74F04";
const PUDAR: &str = "#E0D3CB";
const NETRAL: &str = "#1B87D6";
const SAMA: &str = "#6A605C";

/// Lebar kolom nama pulau di kiri titik-titik (lihat .nama-pulau), boleh ditimpa tulisan yang panjang.
const NAMA_PULAU: f64 = 108.0;

fn pulau(w: u16) -> usize { match w / 1000 { 0..=2 => 0, 3 => 1, n => n as usize - 3 } }

/// Angka yang diringkas: total, atau satu kategori rincian; `nas` angka Indonesia dari tabel yang sama atau tabel acuannya.
#[derive(Clone)]
pub struct Dasar { i: Isi, v: &'static Angka, kat: Option<&'static str>, nas: Option<&'static Vec<Option<f64>>>, acuan: Option<&'static str>, t1: usize, opsi: Vec<usize>, t0: Option<usize> }

/// Waktu awal yang bisa dipilih: bulan atau triwulannya sama dengan waktu terakhir dan wilayahnya cukup lengkap.
fn pilihan_awal(waktu: &[String], v: &Angka, t: Tingkat, lo: usize, t1: usize) -> Vec<usize> {
    let musim = |i: usize| &waktu[i][..waktu[i].len() - 4];
    let n = |i: usize| v.iter().filter(|(k, a)| Tingkat::dari(**k) == t && a[i].is_some()).count();
    (lo..t1).filter(|i| musim(*i) == musim(t1) && n(*i) * 2 >= n(t1)).collect()
}

pub fn dasar(kd: Kd) -> Option<Dasar> {
    let i = kd.isi.get()?;
    let t = kd.tingkat.get();
    let (v, kat) = match (i.d, i.kat) {
        (Some(d), Some(a)) => { let n = kd.kat.get().min(a.len() - 1); (&a[n], Some(d.kat[n].1.as_str())) }
        _ => (i.utama(0), None),
    };
    let (lo, hi) = i.rentang(t);
    let t1 = waktu_utama(v, t, (lo, hi));
    let opsi = pilihan_awal(&i.s.waktu, v, t, lo, t1);
    let tahun = |x: usize| tahun(&i.s.waktu[x]);
    // bawaannya enam tahun ke belakang
    let t0 = kd.awal.get().filter(|x| opsi.contains(x)).or_else(|| opsi.iter().copied().find(|x| tahun(*x) + 6 >= tahun(t1))).or(opsi.last().copied());
    let a = i.s.acuan.as_ref().filter(|_| kat.is_none() && !v.contains_key(&NAS));
    Some(Dasar { i, v, kat, nas: v.get(&NAS).or(a.map(|a| &a.nilai)), acuan: a.map(|a| a.tabel.as_str()), t1, opsi, t0 })
}

#[derive(Clone, PartialEq, Debug)]
struct Baris { w: u16, no: usize, a: Option<f64>, b: f64, g: f64 }

/// Peringkat perubahan `t0` ke `t1`, yang paling membaik dulu. Wilayah yang pecah di antaranya dilewati: sebelum dan sesudahnya bukan daerah yang sama.
/// Tanpa `t0`, peringkat nilainya. `s` = waktu dan banyaknya angka di belakang koma: yang tampil sama, peringkatnya sama.
fn peringkat_ubah(k: &Katalog, v: &Angka, wil: impl Iterator<Item = u16>, t0: Option<usize>, t1: usize, arah: i8, s: (&[String], usize)) -> Vec<Baris> {
    let m = if arah < 0 { -1.0 } else { 1.0 };
    let mut r: Vec<Baris> = wil.filter_map(|w| { let b = nilai(v, w, t1)?;
        let Some(t0) = t0 else { return Some(Baris { w, no: 0, a: None, b, g: b }) };
        let a = nilai(v, w, t0)?;
        k.pecah(v, w, s.0).is_none_or(|p| p <= t0 || p > t1).then_some(Baris { w, no: 0, a: Some(a), b, g: bulat(b - a, s.1) }) }).collect();
    r.sort_by(|x, y| (y.g * m).total_cmp(&(x.g * m)));
    for n in 0..r.len() { r[n].no = if n > 0 && r[n].g == r[n - 1].g { r[n - 1].no } else { n + 1 }; }
    r
}

fn bulat(v: f64, dec: usize) -> f64 { let p = 10f64.powi(dec as i32); (v * p).round() / p }

fn median(a: &mut [f64]) -> Option<f64> {
    a.sort_by(f64::total_cmp);
    let n = a.len();
    (n > 0).then(|| if n % 2 == 1 { a[n / 2] } else { (a[n / 2 - 1] + a[n / 2]) / 2.0 })
}

/// Pilihan rentang waktu perbandingan, di baris alat.
#[component]
pub fn Periode(kd: Kd) -> impl IntoView {
    move || { let d = dasar(kd)?; let w = &d.i.s.waktu; let t0 = d.t0?;
        Some(view! { <select class="rentang" aria-label="Rentang waktu" on:change=move |e| kd.awal.set(event_target_value(&e).parse().ok())>
            {d.opsi.iter().map(|t| view! { <option value=t.to_string() selected=*t == t0>{format!("{}–{}", w[*t], w[d.t1])}</option> }).collect_view()}</select> }) }
}

#[component]
pub fn Ringkas(kd: Kd) -> impl IntoView {
    let k = kd.k;
    let arah = kd.ind.arah;
    let kotak = NodeRef::<Div>::new();
    let besar = ukur(kotak);
    let (hov, klik, balik) = (RwSignal::new(None::<u16>), RwSignal::new(None::<u16>), RwSignal::new(false));
    let data = Memo::new_with_compare(move |_| dasar(kd), |_, _| true);
    // semua wilayah yang punya nilai terakhir, dan yang bisa dibandingkan dengan waktu awal
    let titik = Memo::new(move |_| data.with(|d| d.as_ref().map_or(vec![], |d| k.tingkat(kd.tingkat.get()).filter_map(|w| Some((w, nilai(d.v, w, d.t1)?))).collect::<Vec<_>>())));
    let urut = Memo::new(move |_| data.with(|d| d.as_ref().map_or(vec![], |d| peringkat_ubah(k, d.v, k.tingkat(kd.tingkat.get()), d.t0, d.t1, arah, (&d.i.s.waktu, d.i.s.dec)))));
    let masuk = move |w: u16| kd.prov.get().is_none_or(|p| w / 100 * 100 == p);
    let fokus = Memo::new(move |_| { let sah = |w: Option<u16>| w.filter(|w| masuk(*w) && titik.with(|t| t.iter().any(|x| x.0 == *w)));
        sah(hov.get()).or(sah(klik.get())).or_else(|| urut.with(|u| u.iter().map(|x| x.w).find(|w| masuk(*w)))).or_else(|| titik.with(|t| t.iter().map(|x| x.0).find(|w| masuk(*w)))) });
    let jenis = move || if kd.tingkat.get() == Tingkat::Kab { "kab/kota" } else { "provinsi" };

    // sebaran per pulau
    let skala = Memo::new(move |_| titik.with(|t| { let (a, b) = t.iter().fold((f64::MAX, f64::MIN), |(a, b), x| (a.min(x.1), b.max(x.1)));
        let z = if b > a { (b - a) * 0.05 } else { (b.abs() * 0.1).max(1.0) }; (a, b, a - z, b + z) }));
    let x = move |v: f64| { let (_, _, lo, hi) = skala.get(); (v - lo) / (hi - lo) * 100.0 };
    // titiknya disebar naik turun sedikit supaya tidak menumpuk
    let y = move |w: u16| (pulau(w) as f64 + 0.5) / 7.0 * 100.0 + if Tingkat::dari(w) == Tingkat::Kab { ((w as u32 * 37 % 23) as f64 / 22.0 - 0.5) * 8.5 } else { 0.0 };
    // angka Indonesia jadi patokan hanya kalau rata-rata, bukan jumlah semua wilayah
    let nas = Memo::new(move |_| data.with(|d| { let d = d.as_ref()?; let n = d.nas?.get(d.t1).copied().flatten()?; (n <= skala.get().1).then_some(n) }));
    // di atas, sama, atau di bawah angka Indonesia, menurut angka yang tampil
    let banding = move |b: f64, n: f64| { let dec = data.with(|d| d.as_ref().map_or(0, |d| d.i.s.dec)); bulat(b, dec).total_cmp(&bulat(n, dec)) };
    let sisi = move |o: Ordering| match (o, arah) { (Ordering::Equal, _) => SAMA, (o, 0) => if o.is_gt() { NETRAL } else { "#C98A00" }, (o, a) => if o.is_gt() == (a > 0) { BAIK } else { BURUK } };
    let warna = move |b: f64| nas.get().map_or(NETRAL, |n| sisi(banding(b, n)));
    let legenda = move || { let n = nas.get()?; let mut c = [0; 3];
        titik.with(|t| for x in t.iter().filter(|x| masuk(x.0)) { c[(banding(x.1, n) as i8 + 1) as usize] += 1; });
        Some(view! { <div class="patokan"><span><i style:background=sisi(Ordering::Greater)></i>"Di atas Indonesia "<b>{c[2]}</b></span><span><i style:background=sisi(Ordering::Less)></i>"Di bawah Indonesia "<b>{c[0]}</b></span>
            {(c[1] > 0).then(|| view! { <span><i style:background=SAMA></i>"Sama "<b>{c[1]}</b></span> })}</div> }) };
    let awan = move || { let mut g: BTreeMap<&str, String> = BTreeMap::new();
        titik.with(|t| for (w, v) in t { g.entry(if masuk(*w) { warna(*v) } else { PUDAR }).or_default().push_str(&format!("M{:.2} {:.2}h0", x(*v), y(*w))); });
        let tebal = if kd.tingkat.get() == Tingkat::Kab { "7" } else { "12" };
        let mut g: Vec<_> = g.into_iter().collect(); g.sort_by_key(|x| x.0 != PUDAR); // yang tidak dipilih di belakang
        g.into_iter().map(|(w, d)| view! { <path d=d stroke=w stroke-width=tebal stroke-opacity=if w == PUDAR { "0.7" } else { "0.55" }/> }).collect_view() };
    let baris_pulau = Memo::new(move |_| titik.with(|t| (0..7).map(|n| median(&mut t.iter().filter(|x| pulau(x.0) == n).map(|x| x.1).collect::<Vec<_>>())).collect::<Vec<_>>()));
    let sumbu = Memo::new(move |_| { let (a, b, lo, hi) = skala.get(); if a > b { return (0, vec![]); }
        let (langkah, g) = garis_bantu(lo, hi);
        let persen = data.with(|d| d.as_ref().is_some_and(|d| d.i.s.satuan.starts_with("persen")));
        (if langkah >= 1.0 { 0 } else { (-langkah.log10().floor()) as usize }, g.into_iter().filter(|v| (a < 0.0 || *v >= 0.0) && (!persen || b > 100.0 || *v <= 100.0)).collect::<Vec<_>>()) });
    let angka_sumbu = move || { let (dec, g) = sumbu.get();
        let lebar = g.iter().map(|v| angka(*v, dec).chars().count()).max().unwrap_or(1) as f64 * 7.5 + 14.0;
        let tiap = (g.len() as f64 * lebar / besar.get().0.max(1.0)).ceil().max(1.0) as usize;
        g.into_iter().step_by(tiap).map(|v| view! { <span style:left=format!("{:.2}%", x(v))>{angka(v, dec)}</span> }).collect_view() };
    let dekat = move |e: &ev::MouseEvent| { let r = e.current_target()?.dyn_into::<web_sys::Element>().ok()?.get_bounding_client_rect();
        let (mx, my) = (e.client_x() as f64 - r.left(), e.client_y() as f64 - r.top());
        titik.with(|t| t.iter().filter(|p| masuk(p.0)).map(|(w, v)| (*w, (x(*v) / 100.0 * r.width() - mx).powi(2) + (y(*w) / 100.0 * r.height() - my).powi(2))).filter(|p| p.1 < 324.0).min_by(|a, b| a.1.total_cmp(&b.1)).map(|p| p.0)) };
    let gerak = move |e: ev::MouseEvent| { let w = dekat(&e); if hov.get_untracked() != w { hov.set(w); } };
    let sorot = move || { let w = fokus.get()?; let v = titik.with(|t| t.iter().find(|x| x.0 == w).map(|x| x.1))?; let dec = data.with(|d| d.as_ref().map(|d| d.i.s.dec))?;
        let (px, py) = (x(v), y(w)); let teks = format!("{} {}", k.nama(w), angka(v, dec));
        // tulisannya di samping titik; kalau tidak muat, digeser ke atas titik supaya tetap di dalam layar
        let (layar, l) = (besar.get().0, teks.chars().count() as f64 * 8.0 + 16.0); let p = px / 100.0 * layar;
        let mau = if px > 50.0 { p - 12.0 - l } else { p + 12.0 }; let geser = mau.min(layar - l).max(-NAMA_PULAU);
        let (kiri, letak) = match (geser == mau, px > 50.0) { (true, true) => (p - 12.0, "translate(-100%,-50%)"), (true, _) => (geser, "translateY(-50%)"), _ => (geser, "translateY(calc(-50% - 22px))") };
        Some(view! { <i class="bulatan" style:left=format!("{px:.2}%") style:top=format!("{py:.2}%") style:background=warna(v)></i>
            <span class="sebut" style:left=format!("{kiri:.0}px") style:top=format!("{py:.2}%") style:transform=letak>{teks}</span> }) };
    let kisi = move || sumbu.get().1.into_iter().map(|v| format!("M{:.2} 0V100", x(v))).collect::<String>();
    let garis_nasional = move || nas.get().map(|n| format!("M{:.2} 0V100", x(n)));
    let garis_median = move || baris_pulau.get().into_iter().enumerate().filter_map(|(n, m)| { let c = (n as f64 + 0.5) / 7.0 * 100.0; m.map(|m| format!("M{:.2} {:.2}V{:.2}", x(m), c - 5.5, c + 5.5)) }).collect::<String>();

    // kartu kiri: Indonesia, atau provinsi yang sedang dipilih kalau angkanya ada
    let kini = move || data.with(|d| { let d = d.as_ref()?; let s = d.i.s;
        let (nama, a) = kd.prov.get().and_then(|p| Some((k.nama(p), d.v.get(&p)?))).filter(|x| x.1[d.t1].is_some()).or(d.nas.map(|a| ("Indonesia", a)))?;
        let v = a.get(d.t1).copied().flatten()?;
        let isi: Vec<(usize, f64)> = (d.t0.unwrap_or(d.t1)..=d.t1).filter_map(|t| Some((t, a[t]?))).collect();
        let (lo, hi) = isi.iter().fold((f64::MAX, f64::MIN), |(l, h), x| (l.min(x.1), h.max(x.1)));
        let p = |(t, v): (usize, f64)| format!("{:.1} {:.1}", (t - isi[0].0) as f64 / (d.t1 - isi[0].0).max(1) as f64 * 100.0, if hi > lo { (hi - v) / (hi - lo) * 40.0 } else { 20.0 });
        let teks = angka(v, s.dec);
        let ukuran = match teks.chars().count() { 0..=7 => 50, 8..=10 => 38, 11..=13 => 29, _ => 24 };
        let ukuran = format!("min({ukuran}px, {}cqw)", 170 / teks.chars().count().max(1));
        let sejak = isi.first().filter(|x| x.0 < d.t1).map(|(t, a)| { let b = v - a; let n = angka(b.abs(), s.dec);
            if angka(b, s.dec) == angka(0.0, s.dec) { format!("Tetap sejak {}", s.waktu[*t]) } else { format!("{} {n} sejak {}", if b < 0.0 { "Turun" } else { "Naik" }, s.waktu[*t]) } });
        Some(view! { <section class="kini"><h2>{nama}", "{s.waktu[d.t1].as_str()}</h2><p class="nilai" style:font-size=ukuran>{teks}</p><p>{sejak}</p>
            {(isi.len() > 1).then(|| view! { <svg aria-hidden="true" viewBox="0 0 100 40" preserveAspectRatio="none" fill="none"><path d=format!("M{}", isi.iter().map(|x| p(*x)).collect::<Vec<_>>().join("L"))/><path class="ujung" d=format!("M{}h0", p(isi[isi.len() - 1]))/></svg> })}</section> }) });
    let jarak = move || data.with(|d| { let d = d.as_ref()?; let s = d.i.s;
        let a: Vec<_> = titik.with(|t| t.iter().copied().filter(|x| masuk(x.0)).collect());
        let hi = a.iter().max_by(|x, y| x.1.total_cmp(&y.1))?; let lo = a.iter().min_by(|x, y| x.1.total_cmp(&y.1))?;
        // dibandingkan dengan waktu awal hanya kalau daerahnya sama persis
        let lama: Vec<f64> = urut.with(|u| u.iter().filter(|x| masuk(x.w)).filter_map(|x| x.a).collect());
        let (j, dulu) = (angka(hi.1 - lo.1, s.dec), lama.iter().copied().fold(f64::MIN, f64::max) - lama.iter().copied().fold(f64::MAX, f64::min));
        let ket = match d.t0 { _ if a.len() < 2 => "Cuma ada satu daerah di sini.".into(), Some(t0) if lama.len() == a.len() => { let l = angka(dulu, s.dec);
                if l == j { format!("Jaraknya tetap {j}.") } else { format!("Jaraknya {}, dari {l} ({}) jadi {j}.", if hi.1 - lo.1 < dulu { "menyempit" } else { "melebar" }, s.waktu[t0]) } }
            _ => format!("Jaraknya {j}.") };
        Some(view! { <section class="jarak"><h2>"Jarak antar"{jenis()}</h2><dl><div><dt>{k.nama(hi.0)}<small>"tertinggi"</small></dt><dd>{angka(hi.1, s.dec)}</dd></div><div><dt>{k.nama(lo.0)}<small>"terendah"</small></dt><dd>{angka(lo.1, s.dec)}</dd></div></dl><p>{ket}</p></section> }) });

    let daftar = move || data.with(|d| { let d = d.as_ref()?; let s = d.i.s;
        let mut a: Vec<Baris> = urut.with(|u| u.iter().filter(|x| masuk(x.w)).cloned().collect());
        if balik.get() { a.reverse(); }
        if a.is_empty() { return Some(view! { <p>"Belum ada yang bisa dibandingkan."</p> }.into_any()); }
        Some(a.into_iter().map(|b| { let w = b.w; let induk = if kd.prov.get().is_none() { k.induk(w) } else { "" };
            let ubah = b.a.map(|a| format!("{}{} → {}", if induk.is_empty() { "" } else { " · " }, angka(a, s.dec), angka(b.b, s.dec)));
            view! { <button type="button" aria-pressed=move || (klik.get().filter(|w| masuk(*w)).or_else(|| urut.with(|u| u.iter().map(|x| x.w).find(|w| masuk(*w)))) == Some(w)).to_string() on:click=move |_| klik.set(Some(w))>
                <small>{b.no}</small><span>{k.nama(w)}<small class="dari"><span>{induk}</span><span>{ubah}</span></small></span><b>{if b.a.is_some() { beda(b.g, s.dec) } else { angka(b.b, s.dec) }}</b></button> } }).collect_view().into_any()) });
    let nama_urut = move || match (data.with(|d| d.as_ref().is_some_and(|d| d.t0.is_some())), arah) { (false, a) if a < 0 => ["Terendah", "Tertinggi"], (false, _) => ["Tertinggi", "Terendah"], (_, a) if a < 0 => ["Paling turun", "Paling naik"], _ => ["Paling naik", "Paling turun"] };
    let catatan = move || data.with(|d| { let d = d.as_ref()?; let lewat = titik.with(Vec::len) - urut.with(Vec::len);
        Some(format!("Tiap titik satu {}. {}{}{}", if kd.tingkat.get() == Tingkat::Kab { "kabupaten/kota" } else { "provinsi" },
            if nas.get().is_some() { format!("Garis putus = angka Indonesia, bukan rata-rata titiknya{}. ", d.acuan.map_or(String::new(), |t| format!(" (tabel {t})"))) } else { String::new() },
            if ["Susenas", "Sakernas", "SUPAS", "SSGI", "SKI"].iter().any(|x| d.i.s.nama.contains(x)) { "Dari survei, jadi beda tipis belum tentu nyata. " } else { "" },
            if lewat > 0 { format!("{lewat} {} tidak masuk peringkat karena pecah wilayah atau datanya kosong. ", jenis()) } else { String::new() })) });
    let akhir = move || data.with(|d| d.as_ref().map_or("", |d| d.i.s.waktu[d.t1].as_str()));

    view! { <div class="ringkas" class:muat=move || kd.isi.get().is_none()><div class="kiri-ringkas">{kini}{jarak}</div>
        <section class="sebaran"><h2>"Sebaran per pulau, "{akhir}{move || data.with(|d| d.as_ref().and_then(|d| d.kat)).map(|n| format!(" · {n}"))}</h2>{legenda}
            <div class="bidang"><div class="nama-pulau">{move || baris_pulau.get().into_iter().enumerate().map(|(n, m)| view! { <span style:top=format!("{:.2}%", (n as f64 + 0.5) / 7.0 * 100.0)>{PULAU[n]}
                    <small>{m.map_or("belum ada data".into(), |m| format!("median {}", angka(m, data.with(|d| d.as_ref().map_or(0, |d| d.i.s.dec)))))}</small></span> }).collect_view()}</div>
                <div class="awan" node_ref=kotak class:tunjuk=move || hov.get().is_some() on:mousemove=gerak on:mouseleave=move |_| hov.set(None) on:click=move |e| if let Some(w) = dekat(&e) { klik.set(Some(w)) }>
                    <svg role="img" aria-label=move || format!("Sebaran {} per pulau, {}", kd.ind.nama, akhir()) viewBox="0 0 100 100" preserveAspectRatio="none" fill="none"><path class="kisi" d=kisi/>{awan}<path class="nasional" d=garis_nasional/><path class="median" d=garis_median/></svg>
                    {move || nas.get().map(|n| { let p = x(n); view! { <span class="cap-nasional" style:left=format!("{p:.2}%") style:transform=format!("translateX(-{p:.0}%)")>"Indonesia "{angka(n, data.with(|d| d.as_ref().map_or(0, |d| d.i.s.dec)))}</span> } })}
                    {sorot}<div class="angka-sumbu">{angka_sumbu}</div></div></div>
            <p class="ket-sumbu">{move || format!("Nilai {}{}. Garis hitam = median pulau", akhir(), match arah { 0 => "", a if a > 0 => ", makin ke kanan makin baik", _ => ", makin ke kiri makin baik" })}</p></section>
        <section class="urutan" aria-label="Peringkat"><div role="group" aria-label="Urutan" class="grup mode">{move || { let n = nama_urut(); [false, true].map(|b| tombol(n[b as usize], b, move || balik.get(), move |b| balik.set(b))).collect_view() }}</div>
            <div class="daftar" tabindex="0" aria-label="Daftar peringkat">{daftar}</div></section></div>
        <p class="sumber">{catatan}<Sumber kd/></p> }
}

#[cfg(test)]
mod uji {
    use super::*;
    #[test]
    fn peringkat_dan_pecah() {
        let k: Katalog = serde_json::from_str(&std::fs::read_to_string("data/katalog.json").unwrap()).unwrap();
        let v: Angka = [(1100, [Some(5.0), Some(3.0)]), (1200, [Some(5.0), Some(6.0)]), (1300, [Some(4.0), Some(5.0)]), (9400, [Some(9.0), Some(1.0)]), (9500, [None, Some(2.0)])].into_iter().map(|(w, a)| (w, a.to_vec())).collect();
        let w = ["2020", "2024"].map(String::from);
        let r = |arah, t0| peringkat_ubah(&k, &v, v.keys().copied(), t0, 1, arah, (&w, 0)).into_iter().map(|b| (b.w, b.no)).collect::<Vec<_>>();
        // 9400 pecah jadi 9500, dan 9500 belum ada di awal: dua-duanya tidak dibandingkan
        assert_eq!(r(1, Some(0)), [(1200, 1), (1300, 1), (1100, 3)]);
        assert_eq!(r(-1, Some(0)), [(1100, 1), (1200, 2), (1300, 2)]);
        assert_eq!(r(1, None)[0], (1200, 1));
        assert_eq!(r(1, None).len(), 5);
        assert_eq!((bulat(-4.7349, 2), bulat(8.0700001, 2)), (-4.73, 8.07));
        assert_eq!(median(&mut [3.0, 1.0, 2.0, 10.0]), Some(2.5));
        assert_eq!([1100, 2171, 3100, 5100, 6100, 7100, 8100, 9100].map(pulau), [0, 0, 1, 2, 3, 4, 5, 6]);
        let w = ["Feb 2024", "Agu 2024", "Feb 2025", "Agu 2025"].map(String::from);
        let v: Angka = [(1100, vec![Some(1.0); 4])].into();
        assert_eq!(pilihan_awal(&w, &v, Tingkat::Prov, 0, 3), [1]);
    }
}
