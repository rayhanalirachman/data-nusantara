use crate::{data::*, indikator::{Isi, Kd, Sumber}, tabel, ukur};
use leptos::{ev, html::Div, prelude::*};
use wasm_bindgen::JsCast;

const WARNA: [&str; 4] = ["#1B87D6", "#F74F04", "#00915F", "#7A3FC4"];
const WARNA_KAT: [&str; 7] = ["#1B87D6", "#F74F04", "#00915F", "#7A3FC4", "#C98A00", "#D6457A", "#9A8D87"];
const HITAM: &str = "#232122";

#[derive(Clone)]
pub struct Deret { pub nama: String, pub warna: &'static str, pub a: Vec<Option<f64>>, pub pecah: Option<usize> }

/// Kategori satu wilayah. Lebih dari enam: lima terbesar, sisanya "Lainnya" kalau kategorinya habis menjumlah ke total.
pub fn deret(kd: Kd, i: Isi, w: u16, t: usize) -> Vec<Deret> {
    let mut a: Vec<_> = i.lapis(Tingkat::dari(w)).into_iter().filter_map(|l| Some(Deret { nama: l.nama.into(), warna: "", a: l.v.get(&w)?.clone(), pecah: kd.k.pecah(l.v, w) })).collect();
    let n = a.len();
    if n > 6 {
        if let Some(tot) = i.total.and_then(|v| v.get(&w)).filter(|_| i.d.is_some_and(|d| d.habis)) {
            a.sort_by(|x, y| y.a[t].unwrap_or(f64::MIN).total_cmp(&x.a[t].unwrap_or(f64::MIN)));
            a.truncate(5);
            let sisa = tot.iter().enumerate().map(|(t, v)| v.filter(|_| a.iter().any(|x| x.a[t].is_some())).map(|v| a.iter().fold(v, |s, x| s - x.a[t].unwrap_or(0.0)))).collect();
            a.push(Deret { nama: format!("Lainnya ({} rincian)", n - 5), warna: "", a: sisa, pecah: None });
        }
        a.truncate(7);
    }
    let lebih = a.len();
    for (n, d) in a.iter_mut().enumerate() { d.warna = WARNA_KAT[if d.nama.starts_with("Lainnya (") && n + 1 == lebih { 6 } else { n }]; }
    a
}

/// Lebar gambar dan lebar kolom nama di kirinya; di HP kolom namanya disempitkan.
fn kiri(lebar: f64, kepala: f64) -> (f64, f64) { let k = if lebar < 600.0 { 100.0 } else { kepala }; (lebar - k, k) }

fn lebar_kolom(ser: &[Deret], s: &Seri, lo: usize) -> f64 {
    let huruf = ser.iter().flat_map(|d| d.a.iter().skip(lo).flatten()).map(|v| angka(*v, s.dec).chars().count()).max().unwrap_or(4);
    let label = s.waktu.iter().skip(lo).map(|w| w.chars().count()).max().unwrap_or(4);
    (huruf.max(label) as f64 * 7.8 + 12.0).max(46.0)
}

/// Grafik garis. Kalau semua waktunya muat, tabel di bawahnya sejajar dengan tiap titik;
/// kalau terlalu panjang, seluruh rentang digambar dan angkanya dibaca dengan menggeser penunjuk.
fn gambar(i: Isi, ser: Vec<Deret>, (lo, hi): (usize, usize), (lebar, kepala): (f64, f64), perubahan: bool) -> impl IntoView {
    let s = i.s;
    let n = hi - lo + 1;
    let muat = lebar <= 0.0 || n as f64 * lebar_kolom(&ser, s, lo) <= lebar;
    let semua: Vec<f64> = ser.iter().flat_map(|d| d.a[lo..=hi].iter().flatten().copied()).collect();
    if semua.is_empty() { return view! { <p class="kosong-grafik">"Belum ada data untuk pilihan ini."</p> }.into_any(); }
    let (a, b) = semua.iter().fold((f64::MAX, f64::MIN), |(a, b), v| (a.min(*v), b.max(*v)));
    let ganjal = if b > a { (b - a) * 0.1 } else { (b.abs() * 0.1).max(1.0) };
    let (bawah, atas) = (a - ganjal, b + ganjal);
    let y = move |v: f64| (atas - v) / (atas - bawah) * 100.0;
    let x = move |t: usize| ((t - lo) as f64 + 0.5) / n as f64 * 100.0;
    let (langkah, garis) = garis_bantu(bawah, atas);
    let dec = if langkah >= 1.0 { 0 } else { (-langkah.log10().floor()) as usize };
    let sorot = RwSignal::new(hi);
    let gerak = move |e: ev::PointerEvent| if let Some(el) = e.current_target().and_then(|t| t.dyn_into::<web_sys::Element>().ok()) {
        let r = el.get_bounding_client_rect();
        let t = lo + (((e.client_x() as f64 - r.left()) / r.width() * n as f64) as usize).min(n - 1);
        if sorot.get_untracked() != t { sorot.set(t); }
    };
    let jalur = |d: &Deret| { let (mut p, mut putus) = (String::new(), true);
        for t in lo..=hi { match d.a[t] { None => putus = true, Some(v) => { p += &format!("{}{:.2} {:.2}", if putus || d.pecah == Some(t) { 'M' } else { 'L' }, x(t), y(v)); putus = false; } } } p };
    let plot = view! { <div class="plot" style:margin-left=format!("{kepala}px") on:pointermove=gerak on:pointerleave=move |_| sorot.set(hi)>
        {garis.into_iter().map(|g| view! { <div class="garis-bantu" style:top=format!("{:.2}%", y(g))><span>{angka(g, dec)}</span></div> }).collect_view()}
        <div class="penunjuk" style:left=move || format!("{:.2}%", x(sorot.get()))></div>
        <svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none" fill="none">{ser.iter().map(|d| view! { <path d=jalur(d) stroke=d.warna vector-effect="non-scaling-stroke"/> }).collect_view()}</svg>
        {(muat || lebar / n as f64 > 20.0).then(|| ser.iter().flat_map(|d| (lo..=hi).filter_map(move |t| Some((t, d.a[t]?))).map(|(t, v)| view! {
            <span class="titik" style:left=format!("{:.2}%", x(t)) style:top=format!("{:.2}%", y(v)) style:background=d.warna title=format!("{} {}: {}", d.nama, s.waktu[t], angka(v, s.dec))></span> }).collect::<Vec<_>>()).collect_view())}</div> };
    if !muat {
        let tiap = (n as f64 * 78.0 / lebar).ceil() as usize; // jarak label supaya tidak bertumpuk
        return view! { <div class="geser">{plot}<div class="sumbu" style:margin-left=format!("{kepala}px")>{(lo..=hi).filter(|t| (hi - t).is_multiple_of(tiap) && x(*t) > 2.0).map(|t| view! { <span class:ujung=t == hi style:left=format!("{:.2}%", x(t))>{s.waktu[t].as_str()}</span> }).collect_view()}</div></div>
            <div class="baca" aria-live="polite"><b>{move || s.waktu[sorot.get()].as_str()}</b>{ser.into_iter().map(|d| view! { <span><i style:background=d.warna></i>{d.nama.clone()}" "<b>{move || atau_strip(d.a[sorot.get()], s.dec)}</b></span> }).collect_view()}</div> }.into_any();
    }
    let ubah = perubahan.then(|| view! { <tr><th scope="row">"Perubahan"</th>{(lo..=hi).map(|t| { let d = &ser[0].a; view! { <td>{(t > lo).then(|| d[t].zip(d[t - 1])).flatten().map_or("–".into(), |(b, a)| beda(b - a, s.dec))}</td> } }).collect_view()}</tr> });
    view! { <div class="geser">{(n > 1).then_some(plot)}<table class="sejajar"><thead><tr><th scope="col" style:width=format!("{kepala}px")>"Waktu"</th>{(lo..=hi).map(|t| view! { <th scope="col" class:sorot=move || sorot.get() == t>{s.waktu[t].as_str()}</th> }).collect_view()}</tr></thead>
        <tbody>{ser.iter().map(|d| view! { <tr><th scope="row" title=d.nama.clone()><i style:background=d.warna></i>{d.nama.clone()}</th>{(lo..=hi).map(|t| view! { <td class:sorot=move || sorot.get() == t>{atau_strip(d.a[t], s.dec)}</td> }).collect_view()}</tr> }).collect_view()}{ubah}</tbody></table></div> }.into_any()
}

#[component]
pub fn Nasional(kd: Kd) -> impl IntoView {
    let kotak = NodeRef::<Div>::new();
    let besar = ukur(kotak);
    let isi = move || { let i = kd.isi.get()?; let (lo, hi) = i.rentang(Tingkat::Nas);
        let mut ser = if i.d.is_some() { deret(kd, i, NAS, hi) } else { vec![] };
        if let Some(a) = i.total.and_then(|v| v.get(&NAS)) { ser.push(Deret { nama: if ser.is_empty() { "Nilai" } else { "Total" }.into(), warna: if ser.is_empty() { WARNA[2] } else { HITAM }, a: a.clone(), pecah: None }); }
        Some((i, lo, hi, ser)) };
    let kepala = move || { let (i, lo, _, ser) = isi()?; let u = ser.iter().find(|d| d.nama == "Total" || d.nama == "Nilai").or(ser.first())?;
        let t = (lo..u.a.len()).rev().find(|t| u.a[*t].is_some())?; let v = u.a[t]?;
        let lama = (lo..t).rev().find_map(|x| Some((x, u.a[x]?)));
        Some(view! { <span class="angka-besar">{angka(v, i.s.dec)}</span><span class="ket-besar"><b>"Indonesia, "{i.s.waktu[t].as_str()}{(u.nama != "Total" && u.nama != "Nilai").then(|| format!(" · {}", u.nama))}</b><br/>
            {lama.map(|(x, l)| format!("{} {} dari {}", if v < l { "Turun" } else { "Naik" }, angka((v - l).abs(), i.s.dec), i.s.waktu[x]))}</span> }) };
    view! { <div class="alat nasional">{kepala}<span class="lentur"></span><button type="button" class="hitam" on:click=move |_| tabel::unduh(kd)>"Unduh CSV"</button></div>
        <div class="grafik" node_ref=kotak>{move || isi().map(|(i, lo, hi, ser)| { let satu = ser.len() == 1; gambar(i, ser, (lo, hi), kiri(besar.get().0, 170.0), satu) })}</div>
        <p class="sumber"><Sumber kd/></p> }
}

#[component]
pub fn Grafik(kd: Kd) -> impl IntoView {
    let kotak = NodeRef::<Div>::new();
    let besar = ukur(kotak);
    // sampai empat wilayah dibandingkan; dengan rincian, satu wilayah saja
    let kab = kd.tingkat.get_untracked() == Tingkat::Kab;
    let bawaan = if kab { [Some(3471), Some(3273), Some(3578), None] } else { [Some(3100), Some(3500), Some(5300), Some(9700)] };
    let slot = RwSignal::new(None::<[Option<u16>; 4]>); // None: pembaca belum memilih
    let satu = RwSignal::new(None::<u16>);
    let daftar = Memo::new(move |_| { let Some(i) = kd.isi.get() else { return vec![] }; let t = kd.tingkat.get(); let v = i.utama(0);
        let akhir = waktu_utama(v, t, i.rentang(t));
        let mut a: Vec<(u16, f64)> = kd.wilayah().into_iter().filter(|w| kd.cocok_cari(*w)).filter_map(|w| Some((w, nilai(v, w, akhir)?))).collect();
        a.sort_by(|x, y| y.1.total_cmp(&x.1)); a });
    let isi_slot = move || kd.isi.get().map_or([None; 4], |i| { let v = i.utama(0);
        let a = slot.get().unwrap_or(bawaan).map(|w| w.filter(|w| v.contains_key(w)));
        if slot.with(Option::is_none) && a == [None; 4] { daftar.with(|d| std::array::from_fn(|n| d.get(n).filter(|_| n < 3).map(|x| x.0))) } else { a } });
    let terpilih = move || satu.get().filter(|w| daftar.with(|d| d.iter().any(|x| x.0 == *w))).or_else(|| daftar.with(|d| d.first().map(|x| x.0)));
    let rinci = move || kd.isi.get().is_some_and(|i| i.d.is_some());
    let akhir = move || kd.isi.get().map_or("", |i| { let t = kd.tingkat.get(); i.s.waktu[waktu_utama(i.utama(0), t, i.rentang(t))].as_str() });
    let pilih = move |w: u16| if rinci() { satu.set(Some(w)) } else {
        let mut a = isi_slot();
        match a.iter().position(|x| *x == Some(w)) { Some(n) => a[n] = None, None => if let Some(n) = a.iter().position(Option::is_none) { a[n] = Some(w) } }
        slot.set(Some(a));
    };
    let tombol = move || { let i = kd.isi.get()?; let (r, a, s) = (rinci(), isi_slot(), terpilih()); let penuh = a.iter().all(Option::is_some);
        Some(daftar.get().into_iter().map(|(w, v)| { let n = a.iter().position(|x| *x == Some(w)); let warna = if r { (s == Some(w)).then_some(HITAM) } else { n.map(|n| WARNA[n]) };
            view! { <button type="button" aria-pressed=warna.is_some().to_string() disabled=!r && penuh && n.is_none() on:click=move |_| pilih(w)><i style:background=warna.unwrap_or("#FFFFFF") style:border-color=warna.unwrap_or("#9A8D87")></i><span>{kd.k.nama(w)}</span><b>{angka(v, i.s.dec)}</b></button> } }).collect_view()) };
    let utama = move || { let i = kd.isi.get()?; let (lo, hi) = i.rentang(kd.tingkat.get()); let v = i.utama(0);
        let ser = if i.d.is_some() { let w = terpilih()?; let mut a = deret(kd, i, w, waktu_utama(v, kd.tingkat.get(), (lo, hi)));
            if let Some(t) = i.total.and_then(|v| v.get(&w)) { if !i.d.is_some_and(|d| d.habis) { a.push(Deret { nama: "Total".into(), warna: HITAM, a: t.clone(), pecah: kd.k.pecah(v, w) }); } } a
        } else {
            // garis Indonesia hanya untuk angka rata-rata: jumlah nasional selalu di atas wilayah terbesar dan menggepengkan grafik
            let akhir = waktu_utama(v, kd.tingkat.get(), (lo, hi));
            let maks = kd.k.tingkat(kd.tingkat.get()).filter_map(|w| nilai(v, w, akhir)).fold(f64::MIN, f64::max);
            let rata = nilai(v, NAS, akhir).is_none_or(|n| n <= maks);
            let mut a: Vec<_> = v.get(&NAS).map(|a| Deret { nama: "Indonesia".into(), warna: HITAM, a: a.clone(), pecah: None }).into_iter().filter(|_| rata).collect();
            a.extend(isi_slot().into_iter().enumerate().filter_map(|(n, w)| { let w = w?; Some(Deret { nama: kd.k.nama(w).into(), warna: WARNA[n], a: v.get(&w)?.clone(), pecah: kd.k.pecah(v, w) }) })); a };
        Some(gambar(i, ser, (lo, hi), kiri(besar.get().0, 184.0), false)) };
    view! { <div class="kolom"><div class="samping"><p>{move || if rinci() { format!("Pilih satu wilayah untuk melihat rinciannya. Nilai {}.", akhir()) } else if isi_slot().iter().all(Option::is_some) { "Sudah 4. Lepas satu untuk mengganti.".into() } else { format!("Pilih sampai 4 wilayah. Nilai {}.", akhir()) }}</p>
            <div class="daftar">{tombol}{move || daftar.with(Vec::is_empty).then(|| view! { <p>"Tidak ada wilayah dengan nama itu."</p> })}</div></div>
        <div class="kanan"><div class="grafik" node_ref=kotak>{utama}</div><p class="sumber"><Sumber kd/>{move || rinci().then(|| terpilih().map(|w| format!(". {}", kd.k.nama(w))))}</p></div></div> }
}
