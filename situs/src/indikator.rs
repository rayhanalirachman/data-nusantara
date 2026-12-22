use crate::{data::*, grafik, peta, ringkas, tabel, Cari, Merek, Tampilan, Tokoh};
use leptos::prelude::*;

/// Data yang sedang tampil: satu pilihan data, dengan atau tanpa rincian.
#[derive(Clone, Copy)]
pub struct Isi { pub s: &'static Seri, pub d: Option<&'static Dim>, pub total: Option<&'static Angka>, pub kat: Option<&'static Vec<Angka>> }

pub struct Lapis { pub nama: &'static str, pub v: &'static Angka }

impl Isi {
    pub fn rentang(&self, t: Tingkat) -> (usize, usize) {
        let r = match self.d { Some(d) if self.total.is_none() => &d.rentang, _ => &self.s.rentang };
        r.get(&t).copied().unwrap_or((0, self.s.waktu.len() - 1))
    }
    /// Angka utama: total, atau kategori yang dipilih kalau memang tidak ada totalnya.
    pub fn utama(&self, kat: usize) -> &'static Angka { self.total.or_else(|| self.kat.and_then(|k| k.get(kat).or(k.first()))).expect("pilihan data tanpa angka") }
    /// Waktu terakhir yang cukup lengkap. Rincian bisa berhenti lebih dulu daripada totalnya.
    pub fn akhir(&self, t: Tingkat) -> usize { waktu_utama(self.lapis(t).first().map_or_else(|| self.utama(0), |l| l.v), t, self.rentang(t)) }
    /// Kategori yang ada angkanya di tingkat ini.
    pub fn lapis(&self, t: Tingkat) -> Vec<Lapis> {
        let (Some(d), Some(k)) = (self.d, self.kat) else { return vec![] };
        d.kat.iter().zip(k).filter(|(_, v)| v.keys().any(|w| Tingkat::dari(*w) == t)).map(|((_, n), v)| Lapis { nama: n, v }).collect()
    }
}

/// Sumber dengan tautan ke halaman aslinya.
#[component]
pub fn Sumber(kd: Kd) -> impl IntoView {
    move || kd.isi.get().map(|i| view! { "Sumber: "{i.s.sumber.as_str()}{if i.s.tabel.is_empty() { ", " } else { ", tabel " }}
        {i.s.tautan.iter().enumerate().map(|(n, (t, u))| view! { {(n > 0).then_some(", ")}<a href=u.as_str() target="_blank" rel="noopener">{t.as_str()}</a> }).collect_view()}
        {(!i.s.diambil.is_empty()).then(|| format!(" (diambil {})", i.s.diambil))} })
}

#[derive(Clone, Copy)]
pub struct Kd {
    pub k: &'static Katalog, pub ind: &'static Indikator, pub tingkat: RwSignal<Tingkat>, pub pilihan: RwSignal<Option<usize>>, pub rinci: RwSignal<Option<usize>>,
    pub kat: RwSignal<usize>, pub waktu: RwSignal<Option<usize>>, pub awal: RwSignal<Option<usize>>, pub prov: RwSignal<Option<u16>>, pub cari: RwSignal<String>, pub mode: RwSignal<Tampilan>, pub isi: RwSignal<Option<Isi>>,
}

impl Kd {
    pub fn ke_provinsi(self, p: u16) { self.cari.set(String::new()); self.prov.set(Some(p)); self.tingkat.set(Tingkat::Kab); }
    /// Wilayah di tingkat ini, mengikuti pilihan provinsi.
    pub fn wilayah(self) -> Vec<u16> {
        let (t, p) = (self.tingkat.get(), self.prov.get());
        self.k.tingkat(t).filter(|w| t != Tingkat::Kab || p.is_none_or(|p| w / 100 * 100 == p)).collect()
    }
    pub fn cocok_cari(self, w: u16) -> bool { self.cari.with(|c| self.k.nama(w).to_lowercase().contains(&c.trim().to_lowercase())) }
}

pub fn tombol<T: Copy + PartialEq + Send + Sync + 'static>(nama: impl IntoView, nilai: T, s: impl Fn() -> T + Copy + Send + Sync + 'static, pilih: impl Fn(T) + 'static) -> impl IntoView {
    view! { <button type="button" class="seg" aria-pressed=move || (s() == nilai).to_string() on:click=move |_| pilih(nilai)>{nama}</button> }
}

#[component]
pub fn HalamanData(k: &'static Katalog, ind: usize, tingkat: Option<Tingkat>, tampilan: Option<Tampilan>) -> impl IntoView {
    let tuj = k.tujuan.iter().filter(|t| t.isi.contains(&ind)).min_by_key(|t| t.no == "+");
    let ind = &k.indikator[ind];
    let ada = ind.tingkat();
    let awal = tingkat.filter(|t| ada.contains(t)).unwrap_or(if ada.contains(&Tingkat::Prov) { Tingkat::Prov } else { ada[0] });
    let kd = Kd {
        k, ind, tingkat: RwSignal::new(awal), pilihan: RwSignal::new(None), rinci: RwSignal::new(None), kat: RwSignal::new(0), waktu: RwSignal::new(None), awal: RwSignal::new(None), prov: RwSignal::new(None),
        cari: RwSignal::new(String::new()), mode: RwSignal::new(tampilan.unwrap_or(Tampilan::Overview)), isi: RwSignal::new(None),
    };
    let galat = RwSignal::new(None::<String>);
    let set = Memo::new(move |_| { let p = ind.pilihan(kd.tingkat.get()); kd.pilihan.get().filter(|i| p.contains(i)).unwrap_or(p[0]) });
    // rincian yang tersedia di tingkat ini; tanpa total, salah satunya wajib dipilih
    let dims = move || { let t = kd.tingkat.get(); ind.set[set.get()].dim.iter().enumerate().filter(move |(_, d)| d.rentang.contains_key(&t)).collect::<Vec<_>>() };
    let dim = Memo::new(move |_| {
        let d = dims();
        kd.rinci.get().filter(|r| d.iter().any(|x| x.0 == *r)).or_else(|| (!ind.set[set.get()].total).then(|| d.first().map(|x| x.0)).flatten())
    });
    let kunci = Memo::new(move |_| (set.get(), dim.get()));
    Effect::new(move |lama: Option<(usize, Option<usize>)>| {
        let kini = kunci.get();
        if lama.is_some_and(|l| l != kini) { kd.kat.set(0); }
        if lama.is_some_and(|l| l.0 != kini.0) { kd.waktu.set(None); kd.awal.set(None); }
        if lama.is_some_and(|l| l != kini) { kd.isi.set(None); } // angka lama jangan tampil di bawah judul pilihan baru
        galat.set(None);
        leptos::task::spawn_local(async move {
            let s = &ind.set[kini.0];
            let d = kini.1.map(|d| &s.dim[d]);
            let hasil = async {
                let total = if s.total { ambil_angka(&s.id).await?.first() } else { None };
                let kat = if let Some(d) = d { Some(ambil_angka(&format!("{}.{}", s.id, d.kode)).await?) } else { None };
                Ok::<_, String>(Isi { s, d, total, kat })
            }.await;
            if kunci.try_get_untracked() != Some(kini) { return; } // sudah pindah pilihan
            match hasil { Ok(i) => kd.isi.set(Some(i)), Err(e) => galat.set(Some(e)) }
        });
        kini
    });
    // alamat ikut berubah supaya bisa dibagikan, tanpa menambah riwayat
    Effect::new(move |_| {
        let h = format!("#/data/{}/{}/{}", ind.kode, kd.tingkat.get().kode(), kd.mode.get().kode());
        if let Ok(r) = window().history() { let _ = r.replace_state_with_url(&wasm_bindgen::JsValue::NULL, "", Some(&h)); }
    });

    let jumlah = |t| match t { Tingkat::Nas => "", Tingkat::Prov => " 38", Tingkat::Kab => " 514" };
    let satu_waktu = Memo::new(move |_| kd.isi.get().is_some_and(|i| { let (a, b) = i.rentang(kd.tingkat.get()); a == b }));
    let mode = Memo::new(move |_| match kd.mode.get() { Tampilan::Grafik if satu_waktu.get() => Tampilan::Peta, m => m });
    let ikon = |m| match m { Tampilan::Overview => "M2 2h6v8H2zM11 2h5v4h-5zM11 9h5v7h-5zM2 13h6v3H2z", Tampilan::Peta => "M2 4l4.500-2 5 2L16 2v12l-4.500 2-5-2L2 16zM6.500 2v12M11.500 4v12", Tampilan::Grafik => "M2 2v14h14M5 11.500l3.500-4 3 2.500L16 4.500", Tampilan::Tabel => "M2 3h14v12H2zM2 7.500h14M7.500 7.500V15" };
    let nama_mode = |m| match m { Tampilan::Overview => "Overview", Tampilan::Peta => "Peta", Tampilan::Grafik => "Grafik", Tampilan::Tabel => "Tabel" };

    view! { <div class="halaman">
        <header class="atas"><div class="sisi"><Merek/></div><Cari k/><div class="sisi kanan"><a class="lunak pil" href="#/katalog">"Katalog data"</a></div></header>
        <div class="judul-data">{tuj.map(|t| view! { <Tokoh t/> })}
            <div class="teks"><h1>{ind.nama.as_str()}</h1><p>{ind.ket.as_str()}" Satuan: "{move || ind.set[set.get()].satuan.as_str()}"."{(!ind.catatan.is_empty()).then(|| view! { <details><summary>"Catatan"</summary><span>{ind.catatan.as_str()}</span></details> })}</p></div>
            <div role="group" aria-label="Tingkat wilayah" class="grup besar">{ada.into_iter().map(|t| tombol(
                view! { {t.nama()}<span class="jumlah">{jumlah(t)}</span> }, t, move || kd.tingkat.get(), move |t| { kd.prov.set(None); kd.cari.set(String::new()); kd.tingkat.set(t) })).collect_view()}</div></div>
        {move || { let (p, d) = (ind.pilihan(kd.tingkat.get()), dims()); let wajib = !ind.set[set.get()].total; let s = set.get();
            (p.len() > 1 || !d.is_empty()).then(|| view! { <div class="saringan" role="group" aria-label="Pilihan data">
                {(p.len() > 1).then(|| view! { <label>"Data"<select on:change=move |e| kd.pilihan.set(event_target_value(&e).parse().ok())>
                    {p.iter().map(|i| view! { <option value=i.to_string() selected=*i == s>{ind.set[*i].nama.as_str()}</option> }).collect_view()}</select></label> })}
                {(!d.is_empty()).then(|| view! { <div class="rincian"><span>"Rincian"</span><div class="grup">
                    {(!wajib).then(|| tombol("Tanpa rincian", None, move || dim.get(), move |x| kd.rinci.set(x)))}
                    {d.iter().map(|(n, d)| tombol(if d.nama == "Rincian" { "Per jenis" } else { d.nama.as_str() }, Some(*n), move || dim.get(), move |x| kd.rinci.set(x))).collect_view()}</div></div> })}
                {move || { let i = kd.isi.get()?; let d = i.d?; let lapis = i.kat?; let t = kd.tingkat.get();
                    let peta = mode.get() == Tampilan::Peta; ((peta || mode.get() == Tampilan::Overview) && t != Tingkat::Nas).then(|| view! { <label>{if peta { "Warna peta" } else { "Yang dilihat" }}<select on:change=move |e| kd.kat.set(event_target_value(&e).parse().unwrap_or(0))>
                        {d.kat.iter().zip(lapis).enumerate().filter(|(_, (_, v))| v.keys().any(|w| Tingkat::dari(*w) == t)).map(|(n, ((_, nama), _))| view! {
                            <option value=n.to_string() selected=move || kd.kat.get() == n>{if peta && d.habis && i.total.is_some() { "Porsi " } else { "" }}{nama.as_str()}</option> }).collect_view()}</select></label> }) }}
            </div> }) }}
        <main class="isi">{move || galat.get().map(|e| view! { <p class="galat" role="alert">{e}". Coba muat ulang halaman."</p> })}
            {move || if kd.tingkat.get() == Tingkat::Nas { view! { <section class="kartu"><grafik::Nasional kd/></section> }.into_any() } else { view! { <section class="kartu">
                <div class="alat"><div role="group" aria-label="Tampilan" class="grup mode">{move || Tampilan::SEMUA.into_iter().filter(|m| *m != Tampilan::Grafik || !satu_waktu.get()).map(|m| tombol(
                        view! { <svg aria-hidden="true" width="18" height="18" viewBox="0 0 18 18" fill="none"><path d=ikon(m)/></svg>{nama_mode(m)} }, m, move || mode.get(), move |m| kd.mode.set(m))).collect_view()}</div>
                    <span class="lentur"></span>
                    {move || (!matches!(mode.get(), Tampilan::Peta | Tampilan::Overview)).then(|| view! { <input type="search" class="cari-wilayah" aria-label="Cari wilayah" placeholder="Cari wilayah" prop:value=kd.cari on:input=move |e| kd.cari.set(event_target_value(&e))/> })}
                    {move || (mode.get() == Tampilan::Overview).then(|| view! { <ringkas::Periode kd/> })}
                    {move || (kd.tingkat.get() == Tingkat::Kab).then(|| view! { <select aria-label="Provinsi" on:change=move |e| kd.prov.set(event_target_value(&e).parse().ok())>
                        <option value="">"Semua provinsi"</option>{k.tingkat(Tingkat::Prov).map(|p| view! { <option value=p.to_string() selected=move || kd.prov.get() == Some(p)>{k.nama(p)}</option> }).collect_view()}</select> })}
                    <tabel::Unduh kd/></div>
                {move || match mode.get() { Tampilan::Overview => view! { <ringkas::Ringkas kd/> }.into_any(), Tampilan::Peta => view! { <peta::Peta kd/> }.into_any(), Tampilan::Grafik => view! { <grafik::Grafik kd/> }.into_any(), Tampilan::Tabel => view! { <tabel::Tabel kd/> }.into_any() }}
            </section> }.into_any() }}</main></div> }
}

