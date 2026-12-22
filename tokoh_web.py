"""Gambar (SVG) tokoh tiap tujuan di katalog situs, dari bentuk di data/tujuan_web.json. Geraknya ada di situs/style.css. Dipakai ekspor_web.py."""

# satu gerakan khas per tujuan: gambar di belakang badan, gambar di depan badan
KHAS = {
    "1": ('<circle class="apung" cx="36" cy="16" r="11" fill="#FFBE45"/>', ""),
    "2": ('<path class="uap" d="M50 16q-5-5 0-10t0-10" stroke="#fff" stroke-width="5"/>', ""),
    "3": ("", ""),  # jantungnya berdetak
    "4": ("", '<path d="M20 5l30-11L80 5 50 16z" fill="#232122"/><path class="ayunan" style="transform-origin:74px 6px" d="M74 6v15" stroke="#FFBE45" stroke-width="4"/>'),
    "5": ("", ""),
    "6": ('<path class="tetes" d="M86 8c5 7 7 10 7 13a7 7 0 0 1-14 0c0-3 2-6 7-13z" fill="#26BDE2"/>', ""),
    "7": ("", '<circle cx="50" cy="50" r="30" fill="#FFDD55"/>'),  # sinarnya berputar
    "8": ('<path class="dorong" d="M26 38V16M17 25l9-9 9 9" stroke="#A21942" stroke-width="5"/>', ""),
    "9": ('<circle class="uap" cx="76" cy="2" r="8" fill="#fff"/><circle class="uap" style="--w:1.8s" cx="76" cy="2" r="8" fill="#fff"/>', ""),
    "10": ("", ""),  # potongannya keluar-masuk
    "11": ("", ""),  # jendelanya menyala
    "12": ('<path class="ayunan" style="transform-origin:26px 40px" d="M22 40q-6-18 2-28 10 8 6 28z" fill="#4C9F38"/>', ""),
    "13": ('<circle class="apung" cx="80" cy="30" r="15" fill="#FFBE45"/>', ""),
    "14": ('<path class="kibas" style="transform-origin:70px 62px" d="M66 62l28-26v52z" fill="#0A97D9" stroke="#0A97D9" stroke-width="3" stroke-linejoin="round"/>', ""),
    "15": ("", ""),
    "16": ("", '<path class="tulis" pathLength="1" d="M41 70l7 7 12-13" stroke="#fff" stroke-width="5"/>'),
    "17": ("", ""),
    "+": ("", ""),
}
GERAK_D2 = {"10": "potong", "11": "lampu"}


def gambar(t, n):
    """Isi <svg viewBox="0 0 100 112"> untuk satu tujuan; n = urutan, supaya geraknya tidak serempak."""
    no, w, d = t["no"], t["w"], t["d"]
    belakang, depan = KHAS[no]
    if no == "14":
        d = "M4 62c12-30 50-36 70-6v12C54 98 16 92 4 62z"  # ekornya bagian sendiri supaya bisa mengibas
    putar = ' class="putar" style="transform-origin:50px 50px"' if no == "7" else ""
    d2 = f'<path class="{GERAK_D2.get(no, "")}" d="{t["d2"]}" fill="#fff" fill-opacity=".8"/>' if t["d2"] else ""
    return (f'<g style="--j:-{n * 0.37:.2f}s"><path d="M38 76v26q0 4-5 4M62 76v26q0 4 5 4" stroke="#232122" stroke-width="6"/>'
            f'<g class="{"detak" if no == "3" else "joget"}">{belakang}<path{putar} d="{d}" fill="{w}" stroke="{w}" stroke-width="3" stroke-linejoin="round"/>{d2}{depan}'
            f'<g transform="{t["t"]}"><g class="mata" style="transform-origin:50px 46px" fill="{t["muka"]}"><circle cx="38" cy="46" r="4"/><circle cx="62" cy="46" r="4"/></g>'
            f'<path d="M43 53q7 9 14 0" stroke="{t["muka"]}" stroke-width="4.5"/></g></g></g>')
