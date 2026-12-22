use crate::{data::Katalog, Cari};
use leptos::prelude::*;

/// Gambar latarnya ada di index.html, supaya halaman depan sudah tampil sebelum WebAssembly selesai diunduh.
#[component]
pub fn Depan(k: &'static Katalog) -> impl IntoView {
    view! { <div class="depan"><main><h1>"Data Nusantara"</h1><Cari k besar=true/><a class="cta" href="#/katalog">"Lihat katalog data"</a><a class="ke-sumber" href="#/sumber">"Sumber data"</a><p class="bukan-resmi">"Situs perorangan, bukan situs resmi BPS atau pemerintah."</p></main></div> }
}
