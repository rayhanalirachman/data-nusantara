use crate::{data::Katalog, Merek};
use leptos::prelude::*;

/// (awal nama sumber di katalog, nama, isi, syarat atau kredit, teks tautan, alamat). Tanpa awal nama: batas peta.
const ASAL: [(&str, &str, &str, &str, &str, &str); 6] = [
    ("Badan Pusat Statistik", "Badan Pusat Statistik (BPS)", "Ekonomi, penduduk, kemiskinan, pendidikan, tenaga kerja, dan sebagian besar indikator SDGs. Nomor tabel di bawah tiap peta dan grafik membuka tabel aslinya.",
        "Layanan ini menggunakan API Badan Pusat Statistik (BPS). Angka bertanda “dihitung” adalah olahan situs ini, bukan produk resmi BPS.", "Ketentuan BPS", "https://www.bps.go.id/id/term-of-use"),
    ("Kementerian Kesehatan", "Kementerian Kesehatan", "Gizi balita, imunisasi, TBC, dan hipertensi dari Riskesdas 2013 dan 2018, SSGI 2021, 2022, dan 2024, serta SKI 2023.",
        "© Badan Kebijakan Pembangunan Kesehatan.", "Situs BKPK", "https://www.badankebijakan.kemkes.go.id/"),
    ("Kementerian Lingkungan Hidup", "Kementerian Lingkungan Hidup", "Kualitas lingkungan (IKLH), kinerja pengelolaan sampah (IKPS), emisi gas rumah kaca, dan data sampah dari SIPSN.",
        "© Kementerian Lingkungan Hidup/Badan Pengendalian Lingkungan Hidup.", "Portal statistik", "https://statistik.kemenlh.go.id/"),
    ("Kementerian ESDM", "Kementerian ESDM", "Porsi energi terbarukan dalam bauran energi nasional.", "Laporan Kinerja Ditjen EBTKE Tahun 2025.", "Buka laporan", "https://esdm.go.id/assets/media/content/content-laporan-kinerja-ditjen-ebtke-tahun-2025.pdf"),
    ("Hansen", "Global Forest Watch", "Tutupan dan kehilangan tutupan pohon, ambang tutupan 30%. Nama wilayah disesuaikan dengan kode BPS.",
        "Hansen/UMD/Google/USGS/NASA, CC BY 4.0. Hansen dkk. (2013), Science 342: 850–853.", "Halaman data", "https://glad.earthengine.app/view/global-forest-change"),
    ("", "Batas wilayah di peta", "Batas kabupaten/kota Badan Informasi Geospasial (BIG), edisi 2026 semester 1, lewat dmxsan/indonesia-admin-boundaries. Garisnya disederhanakan dan pulau yang sangat kecil tidak digambar.",
        "© Badan Informasi Geospasial. Batas ini tidak dapat dijadikan acuan hukum.", "Berkas asal", "https://github.com/dmxsan/indonesia-admin-boundaries"),
];
const LATAR: [&str; 6] = ["#DDF0FC", "#FFE3D6", "#DDF3E7", "#FFF0D2", "#E5F3E6", "#F0E4DD"];

#[component]
pub fn HalamanSumber(k: &'static Katalog) -> impl IntoView {
    let jumlah = |awal: &str| k.indikator.iter().filter(|i| i.set.iter().any(|s| s.sumber.starts_with(awal))).count();
    view! { <div class="halaman"><header class="atas"><div class="sisi"><Merek/></div><a class="lunak pil" href="#/katalog">"Katalog data"</a></header>
        <div class="judul-blok"><h1>"Sumber data"</h1><p>"Situs ini dibuat perorangan, bukan situs resmi BPS atau pemerintah. Kalau memakai data dari sini, cantumkan sumber aslinya dan ikuti ketentuannya. Sumbernya juga ikut di setiap CSV."</p></div>
        <main class="asal">{ASAL.into_iter().zip(LATAR).map(|((awal, nama, isi, kredit, teks, url), latar)| view! { <section style:background=latar>
            <h2>{nama}</h2>{(!awal.is_empty()).then(|| view! { <b>{jumlah(awal)}" indikator"</b> })}<p>{isi}</p><p>{kredit}</p>
            <p class="kaki"><a href=url target="_blank" rel="noopener">{teks}</a></p></section> }).collect_view()}</main></div> }
}

#[cfg(test)]
mod uji {
    #[test]
    fn semua_sumber_tercantum() {
        let k: crate::data::Katalog = serde_json::from_str(&std::fs::read_to_string("data/katalog.json").unwrap()).unwrap();
        for s in k.indikator.iter().flat_map(|i| &i.set) {
            assert!(super::ASAL.iter().any(|a| !a.0.is_empty() && s.sumber.starts_with(a.0)), "{}", s.sumber);
            assert!(!s.tautan.is_empty() && s.tautan.iter().all(|t| t.1.starts_with("https://")), "{}", s.id);
        }
    }
}
