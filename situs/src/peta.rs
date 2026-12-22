use crate::{data::*, grafik::deret, indikator::{Kd, Sumber}};
use leptos::{ev, prelude::*};
use std::collections::BTreeMap;
use wasm_bindgen::JsCast;

const HIJAU: [&str; 5] = ["#D5F0E3", "#9DDBBE", "#57C295", "#12A06B", "#00573A"];
const KOSONG: &str = "#E9E1DC";

/// Angka yang diwarnai: nilai apa adanya, atau porsi satu kategori terhadap total.
#[derive(Clone, Copy)]
struct Dasar { v: &'static Angka, bagi: Option<&'static Angka>, dec: usize, kat: Option<&'static str> }
impl Dasar {
    fn nilai(&self, w: u16, t: usize) -> Option<f64> {
        let v = nilai(self.v, w, t)?;
        match self.bagi { None => Some(v), Some(b) => nilai(b, w, t).filter(|b| *b != 0.0).map(|b| v / b * 100.0) }
    }
    fn teks(&self, v: f64) -> String { format!("{}{}", angka(v, self.dec), if self.bagi.is_some() { "%" } else { "" }) }
}

#[derive(Clone, PartialEq, Default)]
struct Warna { batas: Vec<f64>, urut: Vec<f64>, isi: BTreeMap<u16, &'static str> }
/// Warna ke-i dari n: tetap memakai rentang penuh walau kelompoknya kurang dari lima.
fn hijau(i: usize, n: usize) -> &'static str { HIJAU[if n < 2 { 2 } else { (i * 4 + (n - 1) / 2) / (n - 1) }] }

#[component]
pub fn Peta(kd: Kd) -> impl IntoView {
    let k = kd.k;
    let geo = RwSignal::new(None::<&'static Geo>);
    let galat = RwSignal::new(None::<String>);
    leptos::task::spawn_local(async move { match ambil_geo().await { Ok(g) => { geo.try_set(Some(g)); } Err(e) => { galat.try_set(Some(e)); } } });
    let hov = RwSignal::new(None::<u16>);
    let klik = RwSignal::new(None::<u16>);
    let dasar = move || kd.isi.get().map(|i| match (i.d, i.kat) {
        (Some(d), Some(kat)) => { let n = kd.kat.get().min(kat.len() - 1); let porsi = d.habis && i.total.is_some();
            Dasar { v: &kat[n], bagi: i.total.filter(|_| porsi), dec: if porsi { 1 } else { i.s.dec }, kat: Some(&d.kat[n].1) } }
        _ => Dasar { v: i.utama(0), bagi: None, dec: i.s.dec, kat: None },
    });
    let rentang = move || kd.isi.get().map_or((0, 0), |i| i.rentang(kd.tingkat.get()));
    let waktu = Memo::new(move |_| { let (lo, hi) = rentang(); kd.waktu.get().filter(|t| (lo..=hi).contains(t)).unwrap_or_else(|| dasar().map_or(hi, |d| waktu_utama(d.v, kd.tingkat.get(), (lo, hi)))) });
    let label = move || kd.isi.get().map_or("", |i| i.s.waktu.get(waktu.get()).map_or("", String::as_str));
    // kelompok warna dihitung dari semua wilayah di tingkat ini, jadi tidak berubah saat satu provinsi diperbesar
    let warna = Memo::new(move |_| {
        let Some(d) = dasar() else { return Warna::default() };
        let t = waktu.get();
        let ada: Vec<(u16, f64)> = k.tingkat(kd.tingkat.get()).filter_map(|w| Some((w, d.nilai(w, t)?))).collect();
        let mut urut: Vec<f64> = ada.iter().map(|x| x.1).collect();
        urut.sort_by(f64::total_cmp);
        let batas = batas_kelas(&urut);
        let isi = ada.into_iter().map(|(w, v)| (w, hijau(batas.iter().filter(|b| v >= **b).count(), batas.len() + 1))).collect();
        Warna { batas, urut, isi }
    });
    let warnai = move |w: u16| warna.with(|x| x.isi.get(&w).copied().unwrap_or(KOSONG));
    let tampil = Memo::new(move |_| kd.wilayah());
    let pilih = Memo::new(move |_| {
        let a = tampil.get();
        let sah = |w: Option<u16>| w.filter(|w| a.contains(w));
        sah(hov.get()).or(sah(klik.get())).unwrap_or_else(|| {
            let (d, t) = (dasar(), waktu.get());
            let n = |w: u16| d.and_then(|d| d.nilai(w, t));
            if a.contains(&3200) && n(3200).is_some() { return 3200; }
            a.iter().copied().filter(|w| n(*w).is_some()).max_by(|x, y| n(*x).partial_cmp(&n(*y)).unwrap()).unwrap_or(a[0])
        })
    });
    let di = |e: &web_sys::EventTarget| e.dyn_ref::<web_sys::Element>().and_then(|e| e.get_attribute("data-k")).and_then(|k| k.parse::<u16>().ok());
    let lewat = move |e: ev::MouseEvent| if let Some(w) = e.target().as_ref().and_then(di) { if hov.get_untracked() != Some(w) { hov.set(Some(w)); } };
    let tekan = move |e: ev::MouseEvent| if let Some(w) = e.target().as_ref().and_then(di) { klik.set(Some(w)); };

    let gambar = move || geo.get().map(|g| {
        let kab = kd.tingkat.get() == Tingkat::Kab;
        let zoom = kab.then(|| kd.prov.get()).flatten();
        let vb = zoom.and_then(|p| g.kotak.get(&p)).map_or("0 300 24100 8750".to_string(), |b| {
            let m = ((b[2] - b[0]).max(b[3] - b[1]) as f64 * 0.04) as i32;
            format!("{} {} {} {}", b[0] - m, b[1] - m, b[2] - b[0] + 2 * m, b[3] - b[1] + 2 * m)
        });
        let bentuk = move |w: u16| if kab { &g.kab } else { &g.prov }.get(&w).map_or("", String::as_str);
        view! { <svg role="img" aria-label=move || format!("Peta {} {}", kd.ind.nama, label()) class="gambar" class:kab=kab class:zoom=zoom.is_some() viewBox=vb preserveAspectRatio=if zoom.is_some() { "xMidYMid meet" } else { "xMaxYMid meet" }
            on:mouseover=lewat on:mouseleave=move |_| hov.set(None) on:click=tekan>
            {zoom.map(|_| view! { <path class="latar" d=g.semua.as_str()/><path class="batas" d=g.batas.as_str()/> })}
            <g class="wilayah">{tampil.get().into_iter().map(|w| view! { <path data-k=w.to_string() d=bentuk(w) style:fill=move || warnai(w)/> }).collect_view()}</g>
            {zoom.is_none().then(|| view! { <path class="batas" d=g.batas.as_str()/> })}
            <path class="sorot" d=move || bentuk(pilih.get()) style:fill=move || if kab { "none" } else { warnai(pilih.get()) }/></svg> }
    });
    let kartu = move || { let d = dasar()?; let i = kd.isi.get()?; let (w, t) = (pilih.get(), waktu.get());
        let v = d.nilai(w, t);
        let kab = kd.tingkat.get() == Tingkat::Kab;
        let teks = v.map_or("–".into(), |v| d.teks(v));
        let ukuran = match teks.chars().count() { 0..=7 => "42px", 8..=10 => "32px", 11..=13 => "25px", _ => "21px" };
        let pecah = k.pecah(d.v, w, &i.s.waktu).filter(|p| *p <= t).unwrap_or(0);
        let awal = (rentang().0.max(pecah)..t).find(|x| d.nilai(w, *x).is_some());
        let sejak = v.zip(awal).map(|(v, a)| { let b = v - d.nilai(w, a).unwrap();
            format!("{} {}{} sejak {}", if b < 0.0 { "Turun" } else { "Naik" }, angka(b.abs(), d.dec), if d.bagi.is_some() { " poin" } else { "" }, i.s.waktu[a]) });
        let bisa_turun = !kab && kd.ind.tingkat().contains(&Tingkat::Kab);
        let n_kab = k.tingkat(Tingkat::Kab).filter(|x| x / 100 * 100 == w).count();
        Some(view! { <div class="rec" aria-live="polite"><h2>{k.nama(w)}</h2><p class="sub">{if kab { k.induk(w) } else { "Provinsi" }}{d.kat.map(|n| format!(" · {}{}", if d.bagi.is_some() { "porsi " } else { "" }, n))}</p>
            <p class="nilai" style:font-size=ukuran>{teks}</p>
            <p>{match v { Some(v) => warna.with(|x| format!("Peringkat {} dari {}", peringkat(&x.urut, v), x.urut.len())), None => format!("Belum ada data {}", label()) }}<br/>{sejak}</p>
            {i.d.map(|_| view! { <ul>{deret(kd, i, w, t).into_iter().map(|c| view! { <li><i style:background=c.warna></i><span>{c.nama}</span><b>{atau_strip(c.a.get(t).copied().flatten(), i.s.dec)}</b></li> }).collect_view()}</ul> })}
            {bisa_turun.then(|| view! { <button type="button" class="hitam" on:click=move |_| kd.ke_provinsi(w)>"Lihat "{n_kab}" kabupaten/kota"</button> })}</div> }) };
    let legenda = move || { let d = dasar()?; Some(warna.with(|x| { let (b, n) = (&x.batas, x.batas.len() + 1);
        let mut a: Vec<(&str, String)> = if x.urut.is_empty() { vec![] } else if b.is_empty() { vec![(hijau(0, 1), format!("semua {}", d.teks(x.urut[0])))] } else {
            (0..n).map(|i| (hijau(i, n), if i == 0 { format!("di bawah {}", d.teks(b[0])) } else if i == n - 1 { format!("{} ke atas", d.teks(b[i - 1])) } else { format!("mulai {}", d.teks(b[i - 1])) })).collect() };
        if tampil.with(|t| t.iter().any(|w| !x.isi.contains_key(w))) { a.push((KOSONG, "belum ada".into())); }
        a.into_iter().map(|(w, t)| view! { <span><i style:background=w></i>{t}</span> }).collect_view() })) };
    view! { <div class="peta">{move || galat.get().map(|e| view! { <p class="galat" role="alert">{e}</p> })}{gambar}{kartu}</div>
        <div class="bawah"><div class="legenda">{legenda}</div>
            <label class="geser-waktu"><b>{label}</b>{move || { let (lo, hi) = rentang(); (hi > lo).then(|| view! { <input type="range" aria-label="Waktu" aria-valuetext=label min=lo max=hi step="1" prop:value=move || waktu.get().to_string()
                on:input=move |e| kd.waktu.set(event_target_value(&e).parse().ok())/> }) }}</label>
            <span class="sumber"><Sumber kd/>". Batas: "<a href="#/sumber">"BIG 2026"</a></span></div> }
}
