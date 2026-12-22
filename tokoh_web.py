"""Gambar (SVG) tokoh tiap tujuan di katalog situs, dari bentuk di data/tujuan_web.json. Geraknya ada di situs/style.css. Dipakai ekspor_web.py."""

D = "#232122"
# per tujuan: bahu kiri, bahu kanan (None = tanpa tangan), gambar di belakang badan, gambar di depan badan
KHAS = {
    "1": ((14, 60), (86, 66),
          '<g class="uap" style="--w:3.4s"><rect x="26" y="10" width="34" height="20" rx="3" fill="#5FBF86" transform="rotate(-9 43 20)"/><circle cx="43" cy="19" r="5" fill="#D8F3E2"/></g><g class="koin" style="transform-origin:70px 14px"><circle cx="70" cy="15" r="10" fill="#D99313"/><circle cx="70" cy="14" r="10" fill="#FFBE45"/><path d="M67 18v-8h3.5a2.5 2.5 0 0 1 0 5H67M70 15l3 3" stroke="#8A5A00" stroke-width="2"/></g>',
          '<path d="M20 34h48" stroke="#fff" stroke-opacity=".6" stroke-width="2" stroke-dasharray="4 5"/><path d="M89 36H76a7 7 0 0 0 0 14h13z" fill="#A81426"/><circle cx="78" cy="43" r="2.6" fill="#FFBE45"/>'),
    "2": ((8, 60), (92, 60),
          '<g stroke="#fff" stroke-width="4"><path class="uap" d="M38 14q-5-5 0-10t0-10"/><path class="uap" style="--w:2.7s" d="M58 12q-5-5 0-10t0-10"/></g><path d="M20 44c2-24 58-24 60 0z" fill="#fff"/><g stroke="#DCD3C4" stroke-width="2.5"><path d="M34 36l3-2M46 31l3 1M58 38l3-2M42 39l3 1"/></g><circle cx="64" cy="32" r="6" fill="#E5533D"/><path d="M30 34q-2-12 10-14 2 12-10 14z" fill="#4C9F38"/>',
          '<path d="M8 52l7 5 7-5 7 5 7-5 7 5 7-5 7 5 7-5 7 5 7-5 7 5 7-5" stroke="#fff" stroke-opacity=".7" stroke-width="2.5" transform="translate(0 -4)"/>'),
    "3": ((13, 48), (87, 48),
          '<path class="naik" d="M88 10c-7-5-9-9-7-12 2-2 6-2 7 1 1-3 5-3 7-1 2 3 0 7-7 12z" fill="#FF8A73"/>',
          '<path d="M27 17v13M20.5 23.5h13" stroke="#fff" stroke-width="5"/><path class="tulis" pathLength="1" d="M32 68h9l4-7 6 13 5-9 2 3h8" stroke="#fff" stroke-width="3"/>'),
    "4": ((18, 54), (82, 54), "",
          '<path d="M27 11v76" stroke="#8E0F1E" stroke-width="3"/><path d="M34 74h34M34 80h22" stroke="#fff" stroke-opacity=".6" stroke-width="3"/><path d="M34 5v9q16 8 32 0V5z" fill="#3A3634"/><path d="M22 4l28-10L78 4 50 14z" fill="#232122"/><g class="ayunan" style="transform-origin:73px 5px"><path d="M50 4l23 2v13" stroke="#FFBE45" stroke-width="2.5"/><circle cx="73" cy="21" r="3" fill="#FFBE45"/></g>'),
    "5": ((9, 62), (91, 62),
          '<g class="apung"><circle cx="50" cy="20" r="12" fill="#fff"/><path d="M45 17h10M45 23h10" stroke="#FF3A21" stroke-width="3.5"/></g>',
          '<circle cx="66" cy="62" r="25" fill="#FF7A66" fill-opacity=".55"/><path d="M16 54a19 19 0 0 1 11-10M72 43a19 19 0 0 1 10 8" stroke="#fff" stroke-opacity=".7" stroke-width="4"/>'),
    "6": ((17, 66), (83, 66),
          '<path class="tetes" d="M12 20c5 7 7 10 7 13a7 7 0 0 1-14 0c0-3 2-6 7-13z" fill="#26BDE2"/><path class="tetes" style="--w:1.9s" d="M88 10c4 6 6 8 6 11a6 6 0 0 1-12 0c0-3 2-5 6-11z" fill="#7FD9EF"/>',
          '<path d="M24 62q2-12 12-22" stroke="#fff" stroke-opacity=".75" stroke-width="5"/><path d="M34 82q8 5 16 0t16 0" stroke="#fff" stroke-opacity=".6" stroke-width="3"/>'),
    "7": ((16, 58), (84, 58),
          '<path class="lampu" d="M96 2l-11 14h8l-4 12 13-16h-8z" fill="#fff" stroke="#E0A800" stroke-width="2"/>',
          '<circle cx="50" cy="50" r="30" fill="#FFDD55"/><path d="M28 44a24 24 0 0 1 12-14" stroke="#fff" stroke-opacity=".8" stroke-width="4"/>'),
    "8": ((14, 70), (86, 58),
          '<path class="dorong" d="M26 38V16M17 25l9-9 9 9" stroke="#A21942" stroke-width="5"/>',
          '<path d="M44 37v8M70 16v12" stroke="#fff" stroke-opacity=".5" stroke-width="4"/><path d="M39 50v8M65 30v28" stroke="#74102E" stroke-width="3"/><path d="M75 17h6M75 23h6" stroke="#fff" stroke-opacity=".5" stroke-width="2.5"/>'),
    "9": ((12, 68), (89, 68),
          '<g fill="#fff"><circle class="uap" cx="72" cy="4" r="7"/><circle class="uap" style="--w:1.3s" cx="80" cy="0" r="8"/><circle class="uap" style="--w:2.5s" cx="74" cy="-2" r="6"/></g><g class="putar" style="transform-origin:20px 24px"><circle cx="20" cy="24" r="8" stroke="#B8450F" stroke-width="6"/><path d="M20 10v4M20 34v4M6 24h4M30 24h4M10 14l3 3M27 31l3 3M30 14l-3 3M13 31l-3 3" stroke="#B8450F" stroke-width="5" stroke-linecap="butt"/></g>',
          '<path d="M64 18h18M64 25h18" stroke="#fff" stroke-opacity=".75" stroke-width="3.5" stroke-linecap="butt"/><g fill="#FFE3A6"><rect class="lampu" x="18" y="76" width="10" height="8" rx="1.5"/><rect x="45" y="76" width="10" height="8" rx="1.5"/><rect class="lampu" style="--w:.8s" x="72" y="76" width="10" height="8" rx="1.5"/></g>'),
    "10": ((12, 62), (84, 66),
           '<g class="potong"><path d="M54 46V8a38 38 0 0 1 38 38z" fill="#fff"/><path d="M62 24q12 3 16 14" stroke="#F0A6C6" stroke-width="3.5"/></g>',
           '<path d="M20 44a30 30 0 0 1 16-19" stroke="#fff" stroke-opacity=".6" stroke-width="4"/>'),
    "11": ((10, 68), (92, 68),
           '<path d="M46 12V0" stroke="#232122" stroke-width="2.5"/><circle class="lampu" cx="46" cy="-2" r="3.5" fill="#E5243B"/><path class="apung" d="M72 20a6 6 0 0 1 1-12 9 9 0 0 1 16-1 7 7 0 0 1 2 13z" fill="#fff"/>',
           '<path d="M32 44v42M62 36v50" stroke="#D97E0C" stroke-width="2.5"/><g fill="#FFF6CF"><rect class="lampu" x="38" y="19" width="6" height="7" rx="1"/><rect x="49" y="19" width="6" height="7" rx="1"/><rect class="lampu" style="--w:1.1s" x="38" y="31" width="6" height="7" rx="1"/><rect class="lampu" style="--w:.5s" x="49" y="31" width="6" height="7" rx="1"/><rect x="69" y="41" width="6" height="7" rx="1"/><rect class="lampu" style="--w:1.4s" x="79" y="41" width="6" height="7" rx="1"/><rect class="lampu" style="--w:.9s" x="16" y="49" width="6" height="6" rx="1"/></g>'),
    "12": ((16, 66), (84, 66),
           '<g class="ayunan" style="transform-origin:26px 40px"><path d="M22 40q-6-18 2-28 10 8 6 28z" fill="#4C9F38"/><path d="M25 38V20" stroke="#2F7A1F" stroke-width="2"/></g><path d="M66 42l6-28q2-6 8-4t3 8l-7 26z" fill="#F2A65A"/><path d="M74 20l7 3M71 28l7 3" stroke="#C9782C" stroke-width="2.5"/><path d="M35 36v-8a14.5 14.5 0 0 1 29 0v8" stroke="#fff" stroke-width="6"/>',
           '<circle cx="35.5" cy="39" r="2.5" fill="#7A5514"/><circle cx="64.5" cy="39" r="2.5" fill="#7A5514"/><g class="putar" style="transform-origin:50px 79px"><path d="M44 77a6.5 6.5 0 0 1 11-3M56 81a6.5 6.5 0 0 1-11 3" stroke="#fff" stroke-width="2.8"/><path d="M57 70v6h-6zM43 88v-6h6z" fill="#fff"/></g>'),
    "13": ((9, 70), (92, 70),
           '<g class="putar" style="transform-origin:80px 28px"><circle cx="80" cy="28" r="13" fill="#FFBE45"/><path d="M80 7v5M80 44v5M59 28h5M96 28h5M65 13l4 4M91 39l4 4M95 13l-4 4M69 39l-4 4" stroke="#FFBE45" stroke-width="4"/></g>',
           '<path d="M32 42a18 18 0 0 1 14-11" stroke="#fff" stroke-opacity=".6" stroke-width="4"/><g stroke="#8CCBEA" stroke-width="3.5"><path class="tetes" d="M24 76v5"/><path class="tetes" style="--w:1.2s" d="M76 76v5"/><path class="tetes" style="--w:2.1s" d="M50 79v5"/></g>'),
    "14": (None, None,
           '<g stroke="#0A97D9" stroke-width="2.5" fill="#fff" fill-opacity=".5"><circle class="uap" cx="10" cy="34" r="5"/><circle class="uap" style="--w:1.4s" cx="20" cy="28" r="3.5"/><circle class="uap" style="--w:2.6s" cx="6" cy="24" r="3"/></g><path d="M30 44q8-18 28-12l2 12z" fill="#0777AE"/><path class="kibas" style="transform-origin:70px 62px" d="M68 62l26-26v52z" fill="#0A97D9" stroke="#0A97D9" stroke-width="3"/>',
           '<path class="kibas" style="transform-origin:58px 70px" d="M57 64q14 2 12 16-12 0-12-16z" fill="#0777AE"/><path d="M58 47q5 5 1 11M66 50q4 5 1 9" stroke="#fff" stroke-opacity=".55" stroke-width="2.5"/>'),
    "15": ((23, 60), (77, 60),
           '<g class="apung"><g transform="translate(84 18)"><g class="kepak"><path d="M0 0c-3-9-12-9-11-2 0 5 6 5 11 2 5 3 11 3 11-2 1-7-8-7-11 2z" fill="#FD9D24"/></g><path d="M0-4v9" stroke="#232122" stroke-width="2.5"/></g></g>',
           '<path d="M33.5 68h33v19h-33z" fill="#8A5A2B"/><path d="M43 74v8M56 72v9" stroke="#6B4420" stroke-width="2.5"/><path d="M34 37q16 7 32 0" stroke="#fff" stroke-opacity=".5" stroke-width="3"/><circle cx="50" cy="20" r="2.6" fill="#fff" fill-opacity=".7"/>'),
    "16": ((14, 48), (86, 48), "",
           '<path d="M50 15c9 6 19 8 30 8.5V50c0 16-12 26-30 33-18-7-30-17-30-33V23.5C31 23 41 21 50 15z" stroke="#fff" stroke-opacity=".45" stroke-width="2.5"/><path d="M50 22l2.7 5.4 6 .9-4.4 4.2 1 6-5.3-2.8-5.3 2.8 1-6-4.4-4.2 6-.9z" fill="#FFBE45"/><path class="tulis" pathLength="1" d="M42 71l6 6 11-12" stroke="#7FE0A5" stroke-width="4.5"/>'),
    "17": ((15, 72), (74, 80),
           '<g class="pasang"><path d="M80 6h10a5 5 0 1 1 10 0h8v28H80v-9a5 5 0 1 0 0-9z" fill="#5FA8D3" transform="rotate(10 94 20)"/></g>',
           '<path d="M21 42h16M41 28a10 10 0 0 1 9-4" stroke="#fff" stroke-opacity=".5" stroke-width="4"/>'),
    "+": ((12, 54), (88, 54),
          '<path class="dorong" d="M94 34V14M86 22l8-8 8 8" stroke="#00A86B" stroke-width="5"/>',
          '<circle cx="50" cy="49" r="33" stroke="#fff" stroke-opacity=".5" stroke-width="2.5" stroke-dasharray="3 5"/><path d="M43 34V22h5a3.5 3.5 0 0 1 0 7h-5M48 29l4 5M56 38V27h3a3.5 3.5 0 0 1 0 7h-3" stroke="#fff" stroke-width="2.6"/><g fill="#fff"><circle cx="42" cy="71" r="3"/><path d="M36 80a6 6 0 0 1 12 0zM52 80a6 6 0 0 1 12 0z"/><circle cx="58" cy="71" r="3"/></g>'),
}


def tangan(x, y, kanan):
    """Lengan dari bahu; yang kanan melambai ke atas, yang kiri turun."""
    s = 1 if kanan else -1
    hx, hy = x + (13 if kanan else -8), y + (-15 if kanan else 13)
    kelas = f' class="lambai" style="transform-origin:{x}px {y}px"' if kanan else ""
    return (f'<g{kelas}><path d="M{x - s * 6} {y}q{17 if kanan else -14} {-1 if kanan else 1} {19 if kanan else -14} {hy - y}" stroke="{D}" stroke-width="5"/>'
            f'<g fill="#fff" stroke="{D}" stroke-width="2"><ellipse cx="{hx + (5 if kanan else -5)}" cy="{hy}" rx="3.4" ry="2"/><circle cx="{hx}" cy="{hy}" r="5"/></g></g>')


def gambar(t, n):
    """Isi <svg viewBox="0 0 100 112"> untuk satu tujuan; n = urutan, supaya geraknya tidak serempak."""
    kiri, kanan, belakang, depan = KHAS[t["no"]]
    w, d, id_ = t["w"], t["d"], "b" + t["no"].replace("+", "e")
    if t["no"] == "14":
        d = "M4 62c12-30 50-36 70-6v12C54 98 16 92 4 62z"  # ekornya bagian sendiri supaya bisa mengibas
    a, b = 38, 62  # kaki
    if t["no"] == "7":
        badan = f'<path class="putar" style="transform-origin:50px 50px" d="{d}" fill="{w}" stroke="{w}" stroke-width="3" stroke-linejoin="round"/>'
    else:  # bayangan di sisi kanan bawah: bentuk yang sama, digeser, dipotong oleh bentuknya sendiri
        badan = (f'<clipPath id="{id_}"><path d="{d}"/></clipPath><path d="{d}" fill="{w}" stroke="{w}" stroke-width="3" stroke-linejoin="round"/>'
                 f'<g clip-path="url(#{id_})"><path d="{d}" fill="{D}" fill-opacity=".17"/><path d="{d}" transform="translate(-7 -4)" fill="{w}"/></g>')
    m, gelap = t["muka"], t["muka"] == D
    kilau = f'<g fill="{"#fff" if gelap else D}"><circle cx="{39.5 if gelap else 38.5}" cy="{45 if gelap else 46.5}" r="{1.6 if gelap else 2.2}"/><circle cx="{61.5 if gelap else 60.5}" cy="{45 if gelap else 46.5}" r="{1.6 if gelap else 2.2}"/></g>'
    muka = (f'<g transform="{t["t"]}"><g fill="#FFA39A" fill-opacity=".9"><ellipse cx="31" cy="53" rx="4.5" ry="2.8"/><ellipse cx="69" cy="53" rx="4.5" ry="2.8"/></g>'
            f'<g class="mata" style="transform-origin:50px 46px"><g fill="{m}"><circle cx="38" cy="46" r="4.2"/><circle cx="62" cy="46" r="4.2"/></g>{kilau}</g>'
            f'<path d="M44 52h12c0 9-12 9-12 0z" fill="{m}" stroke="{m}" stroke-width="2" stroke-linejoin="round"/><path d="M47.5 56.5q2.5-2 5 0-2.5 2.2-5 0z" fill="#FF8A73"/></g>')
    sepatu = f'<path d="M{a + 3} 101h-7q-6 0-6 7h13zM{b - 3} 101h7q6 0 6 7H{b - 3}z" fill="#fff" stroke="{D}" stroke-width="2" stroke-linejoin="round"/>'
    return (f'<g style="--j:-{n * 0.37:.2f}s"><path d="M{a} 76v26M{b} 76v26" stroke="{D}" stroke-width="5.5"/>{sepatu}<g class="{"detak" if t["no"] == "3" else "joget"}">{belakang}'
            f'{tangan(*kiri, False) if kiri else ""}{tangan(*kanan, True) if kanan else ""}{badan}{depan}{muka}</g></g>')
