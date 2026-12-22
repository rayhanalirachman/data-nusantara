"""Wilayah induk -> wilayah baru yang lepas darinya. Dipakai ekspor_web.py supaya tren induk diputus di tahun pecahnya.

Kabupaten/kota: yang lepas sejak sekitar 1999; tahunnya diambil dari data (tahun pertama wilayah baru muncul di tabel kemiskinan).
Yang disebut induk adalah wilayah yang memegang kode lamanya.
"""
KAB = """
Aceh Barat: Simeulue, Nagan Raya, Aceh Jaya; Aceh Selatan: Aceh Singkil, Aceh Barat Daya; Aceh Singkil: Kota Subulussalam; Aceh Utara: Bireuen, Kota Lhokseumawe; Aceh Tenggara: Gayo Lues
Aceh Timur: Aceh Tamiang, Kota Langsa; Aceh Tengah: Bener Meriah; Pidie: Pidie Jaya
Tapanuli Selatan: Mandailing Natal, Kota Padangsidimpuan, Padang Lawas, Padang Lawas Utara; Tapanuli Utara: Toba, Humbang Hasundutan; Toba: Samosir; Nias: Nias Selatan, Nias Utara, Nias Barat, Kota Gunungsitoli
Dairi: Pakpak Bharat; Deli Serdang: Serdang Bedagai; Asahan: Batu Bara; Labuhan Batu: Labuhan Batu Selatan, Labuhan Batu Utara
Padang Pariaman: Kepulauan Mentawai, Kota Pariaman; Solok: Solok Selatan; Sijunjung: Dharmasraya; Pasaman: Pasaman Barat
Indragiri Hulu: Kuantan Singingi; Kampar: Pelalawan, Rokan Hulu; Bengkalis: Siak, Rokan Hilir, Kota Dumai, Kepulauan Meranti
Sarolangun: Merangin; Batang Hari: Muaro Jambi; Tanjung Jabung Timur: Tanjung Jabung Barat; Tebo: Bungo; Kerinci: Kota Sungai Penuh
Musi Banyuasin: Banyu Asin; Ogan Komering Ulu: Ogan Komering Ulu Selatan, Ogan Komering Ulu Timur; Ogan Komering Ilir: Ogan Ilir; Lahat: Empat Lawang, Kota Pagar Alam
Muara Enim: Penukal Abab Lematang Ilir, Kota Prabumulih; Musi Rawas: Musi Rawas Utara, Kota Lubuklinggau
Bengkulu Selatan: Kaur, Seluma; Bengkulu Utara: Mukomuko, Bengkulu Tengah; Rejang Lebong: Lebong, Kepahiang
Lampung Selatan: Tanggamus, Pesawaran; Lampung Tengah: Lampung Timur, Kota Metro; Lampung Utara: Way Kanan, Tulangbawang; Tanggamus: Pringsewu; Tulangbawang: Mesuji, Tulang Bawang Barat; Lampung Barat: Pesisir Barat
Bangka: Bangka Barat, Bangka Tengah, Bangka Selatan; Belitung: Belitung Timur; Bintan: Karimun, Natuna, Lingga, Kota Tanjung Pinang; Natuna: Kepulauan Anambas
Kota Jakarta Utara: Kepulauan Seribu; Bandung: Bandung Barat, Kota Cimahi; Ciamis: Pangandaran, Kota Banjar; Bekasi: Kota Bekasi; Bogor: Kota Depok; Tasikmalaya: Kota Tasikmalaya
Malang: Kota Batu; Serang: Kota Cilegon, Kota Serang; Tangerang: Kota Tangerang Selatan
Sumbawa: Sumbawa Barat; Lombok Barat: Lombok Utara; Bima: Kota Bima; Flores Timur: Lembata; Kupang: Rote Ndao, Sabu Raijua, Kota Kupang; Manggarai: Manggarai Barat, Manggarai Timur
Sumba Barat: Sumba Tengah, Sumba Barat Daya; Ngada: Nagekeo; Belu: Malaka
Sambas: Bengkayang; Bengkayang: Kota Singkawang; Mempawah: Landak, Kubu Raya; Sanggau: Sekadau; Sintang: Melawi; Ketapang: Kayong Utara
Kotawaringin Barat: Sukamara, Lamandau; Kotawaringin Timur: Seruyan, Katingan; Kapuas: Pulang Pisau, Gunung Mas; Barito Selatan: Barito Timur; Barito Utara: Murung Raya
Kotabaru: Tanah Bumbu; Hulu Sungai Utara: Balangan; Banjar: Kota Banjar Baru
Kutai Kartanegara: Kutai Barat, Kutai Timur, Kota Bontang; Kutai Barat: Mahakam Ulu; Paser: Penajam Paser Utara; Bulungan: Malinau, Nunukan, Tana Tidung, Kota Tarakan
Kepulauan Sangihe: Kepulauan Talaud, Siau Tagulandang Biaro; Minahasa: Minahasa Selatan, Minahasa Utara, Kota Tomohon; Minahasa Selatan: Minahasa Tenggara
Bolaang Mongondow: Bolaang Mongondow Utara, Bolaang Mongondow Selatan, Bolaang Mongondow Timur, Kota Kotamobagu
Banggai: Banggai Kepulauan; Poso: Morowali, Tojo Una-Una; Toli-Toli: Buol; Donggala: Parigi Moutong, Sigi; Banggai Kepulauan: Banggai Laut; Morowali: Morowali Utara
Luwu: Luwu Utara, Kota Palopo; Luwu Utara: Luwu Timur; Tana Toraja: Toraja Utara
Konawe: Konawe Selatan, Konawe Utara, Konawe Kepulauan, Kota Kendari; Buton: Bombana, Wakatobi, Kota Baubau, Buton Tengah, Buton Selatan; Kolaka: Kolaka Utara, Kolaka Timur; Muna: Buton Utara, Muna Barat
Gorontalo: Boalemo, Bone Bolango, Gorontalo Utara; Boalemo: Pohuwato; Polewali Mandar: Mamasa; Mamuju: Pasangkayu, Mamuju Tengah
Maluku Tenggara: Kepulauan Tanimbar, Kepulauan Aru, Kota Tual; Maluku Tengah: Buru, Seram Bagian Barat, Seram Bagian Timur; Kepulauan Tanimbar: Maluku Barat Daya; Buru: Buru Selatan
Halmahera Barat: Kepulauan Sula, Halmahera Selatan, Halmahera Utara, Kota Ternate; Halmahera Tengah: Halmahera Timur, Kota Tidore Kepulauan; Halmahera Utara: Pulau Morotai; Kepulauan Sula: Pulau Taliabu
Fakfak: Kaimana, Mimika; Manokwari: Teluk Wondama, Teluk Bintuni, Manokwari Selatan, Pegunungan Arfak; Sorong: Raja Ampat, Sorong Selatan, Tambrauw, Kota Sorong; Sorong Selatan: Maybrat
Jayapura: Sarmi, Keerom; Kepulauan Yapen: Waropen; Biak Numfor: Supiori; Sarmi: Mamberamo Raya; Merauke: Boven Digoel, Mappi, Asmat
Paniai: Nabire, Puncak Jaya, Deiyai, Intan Jaya; Nabire: Dogiyai; Puncak Jaya: Puncak; Jayawijaya: Tolikara, Yahukimo, Pegunungan Bintang, Nduga, Lanny Jaya, Mamberamo Tengah, Yalimo
"""
# induk, provinsi baru, tahun undang-undangnya
PROV = [(3200, 3600, 2000), (1600, 1900, 2000), (7100, 7500, 2000), (8100, 8200, 1999), (1400, 2100, 2002), (7300, 7600, 2004), (9400, 9100, 2003),
        (6400, 6500, 2012), (9100, 9200, 2022), (9400, 9500, 2022), (9400, 9600, 2022), (9400, 9700, 2022)]


def pemekaran(kode, pertama):
    """[[induk, anak, tahun]]; kode = nama kab/kota -> kode, pertama = kode -> tahun pertama di tabel kemiskinan."""
    a = [(kode[i.strip()], kode[x.strip()]) for i, xs in (g.split(":") for b in KAB.strip().splitlines() for g in b.split(";")) for x in xs.split(",")]
    assert len({x for _, x in a}) == len(a)  # satu wilayah baru hanya punya satu induk di sini
    return sorted([int(i), int(x), pertama[x]] for i, x in a) + [list(p) for p in PROV]
