mod data;
mod depan;
mod grafik;
mod indikator;
mod katalog;
mod peta;
mod sumber;
mod tabel;

use data::*;
use leptos::{ev, prelude::*};
use wasm_bindgen::{prelude::*, JsCast};

/// Alamat halaman ada di belakang tanda #, jadi cukup satu berkas HTML di GitHub Pages.
#[derive(Clone, PartialEq)]
pub enum Rute { Depan, Sumber, Katalog(Option<usize>), Data(usize, Option<Tingkat>, Option<Tampilan>) }

#[derive(Clone, Copy, PartialEq)]
pub enum Tampilan { Peta, Grafik, Tabel }
impl Tampilan {
    pub const SEMUA: [Tampilan; 3] = [Tampilan::Peta, Tampilan::Grafik, Tampilan::Tabel];
    pub fn kode(self) -> &'static str { ["peta", "grafik", "tabel"][self as usize] }
}

fn baca_rute(k: &Katalog) -> Rute {
    let h = window().location().hash().unwrap_or_default();
    let a: Vec<&str> = h.trim_start_matches(['#', '/']).split('/').collect();
    match a[..] {
        ["sumber", ..] => Rute::Sumber,
        ["katalog", ref s @ ..] => Rute::Katalog(s.first().and_then(|n| k.tujuan.iter().position(|t| kode_tujuan(t) == *n))),
        ["data", kode, ref s @ ..] => match k.indikator.iter().position(|i| i.kode == kode) {
            Some(i) => Rute::Data(i, s.first().and_then(|t| Tingkat::SEMUA.into_iter().find(|x| x.kode() == *t)), s.get(1).and_then(|t| Tampilan::SEMUA.into_iter().find(|x| x.kode() == *t))),
            None => Rute::Katalog(None),
        },
        _ => Rute::Depan,
    }
}
pub fn kode_tujuan(t: &Tujuan) -> &str { if t.no == "+" { "ekonomi" } else { &t.no } }
pub fn isi_input(e: &leptos::ev::Event) -> String { event_target_value(e) }

/// Ukuran kotak (lebar, tinggi) yang ikut berubah saat jendela diubah.
pub fn ukur(el: NodeRef<leptos::html::Div>) -> ReadSignal<(f64, f64)> {
    let (r, w) = signal((0.0, 0.0));
    let pantau = StoredValue::new_local(None::<(web_sys::ResizeObserver, Closure<dyn FnMut()>)>);
    Effect::new(move |_| {
        let Some(e) = el.get() else { return };
        let e: web_sys::Element = (*e).clone().unchecked_into();
        let e2 = e.clone();
        let baca = Closure::<dyn FnMut()>::new(move || {
            let b = (e2.client_width() as f64, e2.client_height() as f64);
            if !w.is_disposed() && r.get_untracked() != b { w.set(b); }
        });
        if let Ok(o) = web_sys::ResizeObserver::new(baca.as_ref().unchecked_ref()) {
            o.observe(&e);
            pantau.update_value(|p| if let Some((lama, _)) = p.replace((o, baca)) { lama.disconnect(); });
        }
    });
    on_cleanup(move || { pantau.try_update_value(|p| if let Some((o, _)) = p.take() { o.disconnect(); }); });
    r
}
#[component]
pub fn Merek() -> impl IntoView {
    view! { <a class="merek" href="#/" aria-label="Data Nusantara, ke halaman depan">
        <svg aria-hidden="true" width="30" height="34" viewBox="0 0 30 34" fill="none"><path d="M2 7v20c0 3 6 5 13 5s13-2 13-5V7z" fill="#5ABFFC"/><ellipse cx="15" cy="7" rx="13" ry="5" fill="#A5DCFF"/><path d="M9 19q1.5-2 3 0M18 19q1.5-2 3 0M12.5 23q2.5 3 5 0" stroke="#232122" stroke-width="1.8" stroke-linecap="round"/></svg>
        "Data Nusantara"</a> }
}

#[component]
pub fn Kaca(#[prop(default = 20)] ukuran: u8) -> impl IntoView {
    view! { <svg class="kaca" aria-hidden="true" width=ukuran height=ukuran viewBox="0 0 26 26" fill="none"><circle cx="11" cy="11" r="8"/><path d="M17 17l6 6"/></svg> }
}

/// Tokoh tiap tujuan: bentuk warna dengan kaki dan muka.
#[component]
pub fn Tokoh(t: &'static Tujuan) -> impl IntoView {
    view! { <svg class="tokoh" aria-hidden="true" viewBox="0 0 100 112" fill="none">
        <path d="M38 80v22q0 4-5 4M62 80v22q0 4 5 4" stroke="#232122" stroke-width="6"/>
        <path d=t.d.as_str() fill=t.w.as_str() stroke=t.w.as_str() stroke-width="3" stroke-linejoin="round"/>
        <path d=t.d2.as_str() fill="#FFFFFF" fill-opacity=".8"/>
        <g transform=t.t.as_str() stroke=t.muka.as_str() stroke-width="4.5"><path d="M34 47q4-6 8 0M58 47q4-6 8 0M43 54q7 9 14 0"/></g></svg> }
}

/// Kotak pencarian indikator dengan saran; dipakai di halaman depan dan halaman data.
#[component]
pub fn Cari(k: &'static Katalog, #[prop(optional)] besar: bool) -> impl IntoView {
    let teks = RwSignal::new(String::new());
    let buka = RwSignal::new(false);
    let saran = move || {
        let t = teks.get();
        let mut a: Vec<_> = k.indikator.iter().enumerate().filter(|(n, i)| {
            i.cocok(&t, &k.tujuan.iter().filter(|g| g.isi.contains(n)).map(|g| g.nama.as_str()).collect::<Vec<_>>().join(" "))
        }).map(|(_, i)| i).collect();
        let awal = t.trim().to_lowercase();
        a.sort_by_key(|i| !i.nama.to_lowercase().contains(&awal)); // yang cocok di namanya dulu
        a.truncate(6);
        a
    };
    let contoh = RwSignal::new(String::new());
    if besar && !window().match_media("(prefers-reduced-motion: reduce)").ok().flatten().is_some_and(|m| m.matches()) {
        let daftar = ["Persentase penduduk miskin", "Pertumbuhan ekonomi", "Stunting balita", "Rata-rata lama sekolah", "Tingkat pengangguran terbuka"];
        let ketik = StoredValue::new((0usize, 0usize, 0u8)); // (kata, huruf, jeda)
        let jam = set_interval_with_handle(move || {
            let (mut n, mut h, jeda) = ketik.get_value();
            if jeda > 0 { return ketik.set_value((n, h, jeda - 1)); }
            h += 1;
            if h > daftar[n].len() { n = (n + 1) % daftar.len(); h = 0; }
            ketik.set_value((n, h, if h == daftar[n].len() { 40 } else { 0 }));
            contoh.set(daftar[n][..h].into());
        }, std::time::Duration::from_millis(60));
        if let Ok(j) = jam { on_cleanup(move || j.clear()); }
    } else if besar {
        contoh.set("Persentase penduduk miskin".into());
    }
    let tutup = move |e: ev::FocusEvent| {
        let ke = e.related_target().and_then(|t| t.dyn_into::<web_sys::Node>().ok());
        let di = e.current_target().and_then(|t| t.dyn_into::<web_sys::Node>().ok());
        if !di.is_some_and(|d| d.contains(ke.as_ref())) { buka.set(false); }
    };
    let tombol = move |e: ev::KeyboardEvent| match e.key().as_str() {
        "Enter" => if let Some(i) = saran().first() { buka.set(false); teks.set(String::new()); let _ = window().location().set_hash(&format!("/data/{}", i.kode)); },
        "Escape" => buka.set(false),
        _ => {}
    };
    view! { <div class="kolomcari" class:besar=besar on:focusin=move |_| buka.set(true) on:focusout=tutup on:keydown=tombol>
        <label class="box"><Kaca ukuran=if besar { 26 } else { 20 }/>
            <input type="search" autocomplete="off" aria-label="Cari indikator" placeholder=move || if besar && !buka.get() { "" } else { "Cari indikator" }
                prop:value=teks on:input=move |e| { buka.set(true); teks.set(isi_input(&e)) }/>
            {move || (besar && !buka.get() && teks.with(String::is_empty)).then(|| view! { <span class="contoh" aria-hidden="true">{contoh}<span class="caret"></span></span> })}
        </label>
        {move || buka.get().then(|| { let a = saran(); view! { <div class="hasil">
            {a.is_empty().then(|| view! { <p>"Belum ada indikator itu."</p> })}
            {a.into_iter().map(|i| view! { <a class="hit" href=format!("#/data/{}", i.kode) on:click=move |_| { buka.set(false); teks.set(String::new()) }><b>{i.nama.as_str()}</b><span>{i.tahun()}</span></a> }).collect_view()}
        </div> } })}
    </div> }
}

#[component]
fn Situs(k: &'static Katalog) -> impl IntoView {
    let rute = RwSignal::new(baca_rute(k));
    window_event_listener(ev::hashchange, move |_| rute.set(baca_rute(k)));
    Effect::new(move |_| document().set_title(&match rute.get() {
        Rute::Depan => "Data Nusantara: ekonomi dan SDGs Indonesia".into(),
        Rute::Sumber => "Sumber data · Data Nusantara".into(),
        Rute::Katalog(t) => format!("{} · Data Nusantara", t.map_or("Katalog data", |t| &k.tujuan[t].nama)),
        Rute::Data(i, ..) => format!("{} · Data Nusantara", k.indikator[i].nama),
    }));
    move || match rute.get() {
        Rute::Depan => view! { <depan::Depan k/> }.into_any(),
        Rute::Sumber => view! { <sumber::HalamanSumber k/> }.into_any(),
        Rute::Katalog(t) => view! { <katalog::HalamanKatalog k buka=t/> }.into_any(),
        Rute::Data(i, t, m) => view! { <indikator::HalamanData k ind=i tingkat=t tampilan=m/> }.into_any(),
    }
}

fn main() {
    std::panic::set_hook(Box::new(|p| leptos::logging::error!("{p}")));
    wasm_bindgen_futures::spawn_local(async {
        let muat = document().get_element_by_id("muat");
        match ambil::<Katalog>("data/katalog.json").await {
            Ok(k) => { if let Some(m) = muat { m.remove(); } mount_to_body(move || view! { <Situs k/> }); }
            Err(e) => if let Some(m) = muat { m.set_inner_html("<p role=\"alert\"></p>"); if let Some(p) = m.first_element_child() { p.set_text_content(Some(&format!("{e}. Coba muat ulang halaman."))); } },
        }
    });
}
