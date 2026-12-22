use crate::{data::*, isi_input, kode_tujuan, Kaca, Merek, Tokoh};
use leptos::prelude::*;

fn kartu(i: &'static Indikator, asal: Option<&'static Tujuan>) -> impl IntoView {
    let paling_rinci = i.tingkat().last().map(|t| match t { Tingkat::Nas => "Nasional", Tingkat::Prov => "Provinsi", Tingkat::Kab => "Kab/kota" });
    view! { <a class="ind" href=format!("#/data/{}", i.kode)>
        {asal.map(|g| view! { <span class="no" style:background=g.w.as_str() style:color=g.teks.as_str()>{g.no.as_str()}</span> })}
        <span class="nama">{i.nama.as_str()}</span><span class="tingkat">{paling_rinci}</span></a> }
}

fn panah(ke: usize, k: &'static Katalog, nama: &'static str, d: &'static str) -> impl IntoView {
    view! { <a class="bulat" href=format!("#/katalog/{}", kode_tujuan(&k.tujuan[ke])) aria-label=nama><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none"><path d=d/></svg></a> }
}

#[component]
pub fn HalamanKatalog(k: &'static Katalog, buka: Option<usize>) -> impl IntoView {
    let cari = RwSignal::new(String::new());
    let n = k.tujuan.len();
    let isi = move || {
        let t = cari.get();
        if !t.trim().is_empty() {
            // satu indikator bisa ada di beberapa tujuan: di hasil pencarian tampil sekali, dengan tujuan pertamanya
            let cocok: Vec<_> = k.indikator.iter().enumerate().filter_map(|(n, i)| {
                let g: Vec<_> = k.tujuan.iter().filter(|g| g.isi.contains(&n)).collect();
                i.cocok(&t, &g.iter().map(|g| g.nama.as_str()).collect::<Vec<_>>().join(" ")).then(|| (i, g.first().copied()))
            }).collect();
            return view! { <div class="judul-blok"><h1>"Katalog data"</h1><p role="status">{cocok.len()}" indikator cocok dengan “"{t.trim().to_string()}"”."</p></div>
                <main class="isi-katalog">{if cocok.is_empty() {
                    view! { <div class="kosong"><p>"Belum ada indikator itu di katalog."</p><button type="button" class="hitam" on:click=move |_| cari.set(String::new())>"Lihat semua tujuan"</button></div> }.into_any()
                } else { view! { <div class="daftar-ind">{cocok.into_iter().map(|(i, g)| kartu(i, g)).collect_view()}</div> }.into_any() }}</main> }.into_any();
        }
        match buka {
            None => view! { <div class="judul-blok"><h1>"Katalog data"</h1><p>{ringkasan(k)}</p></div>
                <main class="isi-katalog"><div class="kotak-tujuan">{k.tujuan.iter().map(|g| view! {
                    <a class="petak" href=format!("#/katalog/{}", kode_tujuan(g)) style:background=g.muda.as_str()>
                        <span class="nomor">{g.no.as_str()}</span><span class="nama">{g.nama.as_str()}</span>
                        <span class="jumlah">{if g.isi.is_empty() { "belum ada data".into() } else { format!("{} indikator", g.isi.len()) }}</span><Tokoh t=g/></a>
                }).collect_view()}</div></main> }.into_any(),
            Some(i) => { let g = &k.tujuan[i]; view! { <main class="isi-katalog"><section class="panel" style:background=g.muda.as_str()>
                <div class="kepala"><a class="bulat" href="#/katalog" aria-label="Kembali ke semua tujuan"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none"><path d="M20 12H4M11 5l-7 7 7 7"/></svg></a>
                    <div class="teks"><h1>{(g.no != "+").then(|| format!("{}. ", g.no))}{g.nama.as_str()}</h1><p>{g.tanya.as_str()}" "{(!g.isi.is_empty()).then(|| format!("{} indikator.", g.isi.len()))}</p></div>
                    {panah((i + n - 1) % n, k, "Tujuan sebelumnya", "M15 5l-7 7 7 7")}{panah((i + 1) % n, k, "Tujuan berikutnya", "M9 5l7 7-7 7")}</div>
                {g.isi.is_empty().then(|| view! { <p class="belum">"Belum ada data yang cukup baik untuk tujuan ini."</p> })}
                <div class="daftar-ind">{g.isi.iter().map(|n| kartu(&k.indikator[*n], None)).collect_view()}</div>
                <span class="besar-tokoh" class:sempit=g.isi.is_empty()><Tokoh t=g/></span></section></main> }.into_any() }
        }
    };
    view! { <div class="halaman"><header class="atas"><div class="sisi"><Merek/></div>
        <div class="kolomcari"><label class="box"><Kaca/><input type="search" autocomplete="off" aria-label="Cari di katalog" placeholder="Cari di katalog" prop:value=cari on:input=move |e| cari.set(isi_input(&e))/></label></div>
        <div class="sisi kanan"><a class="lunak pil" href="#/sumber">"Sumber data"</a></div></header>{isi}</div> }
}

fn ringkasan(k: &Katalog) -> String {
    let isi: Vec<_> = k.tujuan.iter().filter(|t| t.no != "+" && !t.isi.is_empty()).collect();
    let sdg: std::collections::BTreeSet<_> = isi.iter().flat_map(|t| &t.isi).collect();
    let kab = k.indikator.iter().filter(|i| i.tingkat().contains(&Tingkat::Kab)).count();
    format!("{} indikator: {} dalam {} tujuan SDGs, ditambah data dasar ekonomi dan penduduk. {kab} di antaranya sampai kabupaten/kota.", k.indikator.len(), sdg.len(), isi.len())
}
