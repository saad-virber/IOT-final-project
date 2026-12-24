"""art_house.py - our drawing of the house, written as SVG text.

house_albedo()  the materials of the house seen in plain white light
house_lines()   the fine architectural lines, they glow a little at night
wall_mask()     white where a wall stops the light (used by bake.py)
"""

import math
import random

from smart_ui import house_map as H

W, HGT = H.SHEET


def star(cx, cy, r, fill, stroke="none", sw=0, turn=22.5, inner=0.7654):
    """The 8-point star (khatam) of Moroccan zellige tiles."""
    pts = []
    for i in range(16):
        rad = r if i % 2 == 0 else r * inner
        a = math.radians(turn + i * 22.5)
        pts.append(f"{cx + rad * math.cos(a):.2f},{cy + rad * math.sin(a):.2f}")
    return f'<polygon points="{" ".join(pts)}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def rect(x1, y1, x2, y2, fill, r=0, extra=""):
    return f'<rect x="{x1}" y="{y1}" width="{x2 - x1}" height="{y2 - y1}" rx="{r}" fill="{fill}" {extra}/>'


def floor(name, fill):
    return rect(*H.ROOMS[name], fill)


DEFS = f"""
<filter id="sh" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#000" flood-opacity=".55"/></filter>
<filter id="sh2" x="-50%" y="-50%" width="200%" height="200%"><feDropShadow dx="0" dy="1.5" stdDeviation="1.6" flood-color="#000" flood-opacity=".6"/></filter>
<filter id="blur3"><feGaussianBlur stdDeviation="3"/></filter>
<filter id="blur8" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="8"/></filter>
<filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2"/><feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .5 -.12"/></filter>
<filter id="lawn"><feTurbulence type="fractalNoise" baseFrequency=".05 .07" numOctaves="4" seed="4"/><feColorMatrix values="0 0 0 0 .02  0 0 0 0 .1  0 0 0 0 .06  0 0 0 2.2 -.8"/></filter>
<pattern id="kitchen" width="22" height="22" patternUnits="userSpaceOnUse" x="30" y="30">
  <rect width="22" height="22" fill="#8c96a4"/><rect x=".6" y=".6" width="20.8" height="20.8" fill="#a9b3bf"/>
  <path d="M0 0h5.5L0 5.5zM22 0v5.5L16.5 0zM0 22v-5.5L5.5 22zM22 22h-5.5L22 16.5z" fill="#4b7f8c"/></pattern>
<pattern id="zellige" width="42" height="42" patternUnits="userSpaceOnUse" x="17" y="246">
  <rect width="42" height="42" fill="#5d8f96"/>
  {star(0, 0, 14.5, "#3d757e")}{star(42, 0, 14.5, "#3d757e")}{star(0, 42, 14.5, "#3d757e")}{star(42, 42, 14.5, "#3d757e")}
  {star(21, 21, 17.5, "#2f5673")}{star(21, 21, 12.2, "#8fa9a9")}{star(21, 21, 8.6, "#a8814d")}{star(21, 21, 4, "#2f5673")}
  <path d="M21 0v5M21 37v5M0 21h5M37 21h5" stroke="#35566b" stroke-width="1.4"/></pattern>
<pattern id="herring" width="28" height="56" patternUnits="userSpaceOnUse" patternTransform="rotate(45 264 30)">
  <rect width="28" height="56" fill="#8a6547"/>
  <rect x=".5" y=".5" width="13" height="27" fill="#a77b56"/><rect x="14.5" y=".5" width="13" height="27" fill="#99704d"/>
  <rect x=".5" y="28.5" width="27" height="13" fill="#b08560"/><rect x=".5" y="42.5" width="27" height="13" fill="#9f7450"/></pattern>
<pattern id="boards" width="120" height="30" patternUnits="userSpaceOnUse" x="264" y="316">
  <rect width="120" height="30" fill="#6d5a50"/>
  <rect x=".4" y=".4" width="79" height="14.2" fill="#8d7567"/><rect x="80.4" y=".4" width="39.2" height="14.2" fill="#84705f"/>
  <rect x=".4" y="15.4" width="39" height="14.2" fill="#87705f"/><rect x="40.4" y="15.4" width="79.2" height="14.2" fill="#937b6b"/></pattern>
<pattern id="deck" width="10" height="60" patternUnits="userSpaceOnUse" x="646" y="52">
  <rect width="10" height="60" fill="#5c4a3e"/><rect x=".6" width="8.8" height="59.4" fill="#8f7763"/></pattern>
<linearGradient id="sofa" x2="0" y2="1"><stop stop-color="#56708c"/><stop offset="1" stop-color="#435a74"/></linearGradient>
<linearGradient id="steel" x2="1" y2="1"><stop stop-color="#e8eef5"/><stop offset="1" stop-color="#a6b2c0"/></linearGradient>
<linearGradient id="oak" x2="1" y2="1"><stop stop-color="#c79a6c"/><stop offset="1" stop-color="#9d7349"/></linearGradient>
<radialGradient id="leaf"><stop stop-color="#7fb58a"/><stop offset="1" stop-color="#3f7a57"/></radialGradient>
<radialGradient id="pool"><stop stop-color="#7cc6d6"/><stop offset="1" stop-color="#2f7f96"/></radialGradient>
"""


def plant(x, y, r, seed=1, pot=True):
    rnd = random.Random(seed)
    out = [f'<circle cx="{x}" cy="{y}" r="{r * .5}" fill="#c9c2b4" filter="url(#sh2)"/>' if pot else ""]
    out.append('<g filter="url(#sh2)">')
    n = 9
    for layer, size in ((0, 1), (1, .68)):
        for i in range(n):
            a = 360 / n * i + rnd.uniform(-10, 10) + layer * 20
            L = r * size * rnd.uniform(.85, 1.08)
            col = ["#4d8a63", "#5e9c72", "#3f7a57"][i % 3] if layer == 0 else ["#7fb58a", "#6fa87d"][i % 2]
            out.append(f'<path d="M0 0Q{L * .5:.1f} {-L * .3:.1f} {L:.1f} 0Q{L * .5:.1f} {L * .3:.1f} 0 0" fill="{col}" '
                       f'transform="translate({x} {y}) rotate({a:.0f})"/>')
    return "".join(out) + "</g>"


def tree(x, y, r, seed):
    rnd = random.Random(seed)
    out = [f'<ellipse cx="{x + 5}" cy="{y + 8}" rx="{r}" ry="{r * .95}" fill="#000" opacity=".4" filter="url(#blur3)"/>']
    for size, cols in ((1, ["#2f6248", "#356b4e"]), (.74, ["#437f5b", "#4b8a64"]), (.45, ["#639c74", "#74ad82"])):
        for i in range(11):
            a = rnd.uniform(0, 2 * math.pi)
            d = r * size * .55
            out.append(f'<circle cx="{x + d * math.cos(a) - (1 - size) * 5:.1f}" cy="{y + d * math.sin(a) - (1 - size) * 6:.1f}" '
                       f'r="{r * size * .46:.1f}" fill="{cols[i % 2]}"/>')
    return "".join(out)


def house_albedo():
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{HGT}" viewBox="0 0 {W} {HGT}"><defs>{DEFS}</defs>']
    a = o.append
    a(rect(0, 0, W, HGT, "#3a4658"))                                   # the ground around the house
    # ------------------------------------------------ garden and front yard
    a(rect(640, 8, 892, 552, "#4c7a55", 10))
    a('<g clip-path="inset(0 round 10px)"><rect x="640" y="8" width="252" height="544" rx="10" filter="url(#lawn)" fill="#fff"/></g>')
    a(rect(24, 496, 640, 552, "#53617a", 0))
    for i in range(44):
        a(rect(24 + i * 14, 496, 37.2 + i * 14, 524, "#5e6d86" if i % 3 else "#667590"))
        a(rect(max(24, 17 + i * 14), 525, 30.2 + i * 14, 552, "#62718a" if i % 2 else "#5a6982"))
    a(rect(108, 496, 172, 552, "#aab3bf", 2))                          # entrance path + zellige mat
    for y in (508, 526, 544):
        a(f'<path d="M108 {y}h64" stroke="#7d8896" stroke-width="1"/>')
    a(rect(118, 500, 162, 516, "#2c5f73", 2) + star(140, 508, 6.5, "#d9b06a") + star(127, 508, 4, "#d9d3c2") + star(153, 508, 4, "#d9d3c2"))
    for x in (290, 330, 370, 410, 450, 490, 530, 570, 610):            # hedge under the bedroom
        a(tree(x, 526, 17, x))
    a(tree(52, 530, 15, 3))
    a(rect(646, 52, 704, 264, "url(#deck)", 2, 'filter="url(#sh2)"'))    # terrace
    a('<g filter="url(#sh2)">' + rect(656, 74, 692, 126, "#d8d2c4", 6) + rect(659, 77, 689, 92, "#5a9aa6", 5) + "</g>")
    a('<g filter="url(#sh2)">' + rect(656, 188, 692, 240, "#d8d2c4", 6) + rect(659, 191, 689, 206, "#5a9aa6", 5) + "</g>")
    a('<circle cx="674" cy="157" r="13" fill="url(#oak)" filter="url(#sh2)"/><circle cx="674" cy="157" r="4" fill="#d9b06a"/>')
    stones = [(716, 158), (737, 170), (752, 192), (756, 340), (748, 364), (734, 386)]
    for i, (x, y) in enumerate(stones):
        a(f'<ellipse cx="{x}" cy="{y}" rx="10" ry="7.5" fill="#a5aebb" transform="rotate({i * 23} {x} {y})" filter="url(#sh2)"/>')
    # the riad fountain: an 8-point star basin
    a('<g filter="url(#sh)">' + star(712, 440, 47, "#c9c3b2") + "</g>" + star(712, 440, 40, "#2d6f80") + star(712, 440, 35, "url(#pool)")
      + star(712, 440, 13, "#d9d3c2") + star(712, 440, 8, "#2d7f86") + '<circle cx="712" cy="440" r="3" fill="#e9f6fa"/>')
    for k in (18, 24, 30):
        a(f'<circle cx="712" cy="440" r="{k}" fill="none" stroke="#d6f1f7" stroke-opacity=".35" stroke-width=".8"/>')
    a(f'<circle cx="800" cy="262" r="{H.SPRAY + 4}" fill="#5f9364" opacity=".55"/>')
    for x, y, r, s in ((856, 52, 34, 1), (794, 40, 25, 2), (866, 130, 24, 5), (862, 392, 28, 7), (852, 500, 38, 8),
                       (786, 512, 22, 9), (664, 526, 18, 12), (742, 34, 17, 13)):
        a(tree(x, y, r, s))
    rnd = random.Random(5)
    for cx, cy in ((728, 296), (872, 196), (800, 400), (680, 300)):
        for i in range(16):
            a(f'<circle cx="{cx + rnd.gauss(0, 11):.1f}" cy="{cy + rnd.gauss(0, 7):.1f}" r="{rnd.uniform(1.5, 2.9):.1f}" '
              f'fill="{rnd.choice(["#e7a8c4", "#f2d489", "#b79be0", "#e9eef5", "#6fa87d", "#4d8a63"])}"/>')
    # ------------------------------------------------------------- floors
    a('<rect x="24" y="24" width="616" height="472" fill="#000" opacity=".6" filter="url(#blur8)"/>')
    a(rect(24, 24, 640, 496, "#39465a"))
    a(floor("KITCHEN", "url(#kitchen)") + floor("HALL", "url(#zellige)") + floor("LIVING", "url(#herring)") + floor("BEDROOM", "url(#boards)"))
    a(rect(24, 24, 640, 496, "#fff", 0, 'filter="url(#grain)" opacity=".28"'))
    a(rect(256, 150, 264, 214, "#a08466") + rect(256, 262, 264, 302, "#a08466") + rect(256, 366, 264, 414, "#a08466"))  # thresholds
    # soft shadow along the walls
    for r in ("KITCHEN", "HALL", "LIVING", "BEDROOM"):
        x1, y1, x2, y2 = H.ROOMS[r]
        a(f'<svg x="{x1}" y="{y1}" width="{x2 - x1}" height="{y2 - y1}"><rect x="-6" y="-6" width="{x2 - x1 + 12}" height="{y2 - y1 + 12}" '
          'fill="none" stroke="#000" stroke-width="16" opacity=".55" filter="url(#blur3)"/></svg>')
    # ------------------------------------------------------------- living room
    a('<g filter="url(#sh2)">' + rect(372, 106, 528, 250, "#1f3a5c", 3) + rect(376, 110, 524, 246, "none", 2, 'stroke="#d9b06a" stroke-width="1.4"')
      + rect(382, 116, 518, 240, "#2a4a70", 2) + "</g>")
    for x in (404, 450, 496):                                            # Moroccan rug
        for y in (140, 178, 216):
            a(star(x, y, 17, "#8e3f4e") + star(x, y, 11.5, "#d8cdb6") + star(x, y, 7, "#2d7f86"))
    a('<path d="' + "".join(f"M{x} 106v-5M{x} 250v5" for x in range(376, 527, 5)) + '" stroke="#d8cdb6" stroke-width="1.3"/>')
    a('<g filter="url(#sh)">' + rect(374, 72, 526, 122, "#3b5069", 11) + rect(384, 86, 516, 120, "url(#sofa)", 6)
      + '<path d="M428.5 88v31M472 88v31" stroke="#33465c" stroke-width="1.4"/>'
      + rect(374, 84, 388, 122, "#4a627d", 6) + rect(512, 84, 526, 122, "#4a627d", 6) + rect(388, 74, 512, 88, "#4f6883", 6)
      + rect(391, 87, 415, 103, "#c98a4b", 4, 'transform="rotate(-9 403 95)"') + rect(486, 87, 510, 103, "#2d8f96", 4, 'transform="rotate(8 498 95)"') + "</g>")
    a('<g filter="url(#sh)"><ellipse cx="450" cy="178" rx="33" ry="21" fill="url(#oak)"/><ellipse cx="450" cy="178" rx="29" ry="17.5" fill="none" stroke="#7d5a38" stroke-width=".8"/></g>'
      + rect(436, 170, 452, 181, "#e4e8ee", 1, 'transform="rotate(-14 444 175)"') + '<circle cx="466" cy="181" r="4.5" fill="#d9b06a"/><circle cx="466" cy="181" r="2.6" fill="#6b3b2a"/>')
    a('<g filter="url(#sh2)">' + rect(388, 288, 512, 308, "url(#oak)", 2) + "</g>")       # TV bench
    a(rect(394, 291, 418, 304, "#6d4f33", 1) + rect(482, 291, 506, 304, "#6d4f33", 1))
    a(plant(618, 50, 20, 3) + plant(280, 292, 15, 6))
    a('<g filter="url(#sh2)">' + rect(266, 226, 278, 254, "#7a5a3e", 1) + "</g>")
    a('<g filter="url(#sh2)">' + rect(283, 38, 297, 48, "#38465a", 2) + "</g>")            # vacuum dock
    # ------------------------------------------------------------- kitchen
    a('<g filter="url(#sh)">' + rect(84, 30, 254, 62, "#d5dbe3", 1) + rect(84, 58, 254, 62, "#76552f", 0) + "</g>")
    a(rect(104, 36, 142, 55, "#8f9bab", 3) + rect(106, 38, 122, 53, "#6d7989", 2) + rect(124, 38, 140, 53, "#6d7989", 2) + '<path d="M123 33v8" stroke="#eef3f8" stroke-width="2.4"/>')
    a(rect(168, 34, 212, 57, "#1b2330", 2) + "".join(f'<circle cx="{x}" cy="{y}" r="4.2" fill="none" stroke="#7b8798" stroke-width="1"/>' for x in (179, 201) for y in (40.5, 51)))
    a(rect(224, 36, 246, 52, "#b88a5c", 2) + '<circle cx="230" cy="42" r="3" fill="#c94f4f"/><circle cx="237" cy="45" r="3.4" fill="#7fb04f"/>')
    a('<g filter="url(#sh)">' + rect(32, 34, 80, 82, "url(#steel)", 4) + "</g>" + rect(35, 77, 77, 81, "#5d6a7a", 1) + rect(37, 38, 75, 74, "#dfe6ee", 3))
    a('<g filter="url(#sh)">' + rect(31, 180, 77, 226, "url(#steel)", 5) + "</g>" + rect(34, 183, 41, 223, "#5d6a7a", 2)
      + '<circle cx="59" cy="203" r="15.5" fill="#4b5768"/><circle cx="59" cy="203" r="12.5" fill="#1d2a3c"/>')
    for x, y in ((112, 138), (112, 172), (180, 138), (180, 172)):
        a(f'<g filter="url(#sh2)"><circle cx="{x}" cy="{y}" r="11" fill="#5f7a94"/><circle cx="{x}" cy="{y}" r="8" fill="#6f8ba6"/></g>')
    a('<g filter="url(#sh)">' + rect(114, 126, 178, 184, "url(#oak)", 8) + "</g>")
    a("".join(f'<circle cx="{x}" cy="{y}" r="7" fill="#eef1f5"/><circle cx="{x}" cy="{y}" r="4.6" fill="#d8dee6"/>' for x in (127, 165) for y in (140, 170)))
    a('<circle cx="146" cy="155" r="8" fill="#2d7f86"/>' + star(146, 155, 6, "#d9b06a"))
    a(plant(238, 228, 14, 9))
    # ------------------------------------------------------------- hall
    a('<g filter="url(#sh)">' + rect(32, 300, 50, 384, "url(#oak)", 2) + "</g>" + '<circle cx="41" cy="318" r="5.5" fill="#2d7f86"/><circle cx="41" cy="318" r="3" fill="#173f4a"/>'
      + rect(35, 345, 47, 366, "#e4e8ee", 1) + rect(36, 347, 46, 364, "#7b93ad", 1))
    a('<g filter="url(#sh)">' + rect(196, 456, 250, 484, "#7a5a3e", 3) + rect(199, 459, 247, 481, "#c98a4b", 4) + "</g>"
      + '<path d="M215 459v22M231 459v22" stroke="#9c6632" stroke-width="1"/>')
    a(plant(50, 276, 17, 4) + plant(236, 436, 11, 8))
    a('<g filter="url(#sh2)">' + rect(72, 478, 96, 489, "#4d3a2b", 1) + "</g>")
    # ------------------------------------------------------------- bedroom
    a('<g filter="url(#sh2)"><ellipse cx="460" cy="426" rx="118" ry="52" fill="#a7a0b4"/><ellipse cx="460" cy="426" rx="108" ry="45" fill="none" stroke="#7b6fa3" stroke-width="2"/></g>')
    a('<g filter="url(#sh)">' + rect(400, 318, 520, 326, "#5f432c", 2) + rect(404, 324, 516, 440, "#e6eaf0", 7) + "</g>")
    a('<g filter="url(#sh2)">' + rect(412, 330, 456, 356, "#fbfcfe", 7) + rect(464, 330, 508, 356, "#fbfcfe", 7) + "</g>")
    a('<g filter="url(#sh2)">' + rect(402, 366, 518, 442, "#5b5490", 7) + rect(402, 366, 518, 382, "#8279bd", 5) + "</g>")
    a('<path d="M424 442q4-30-3-58M470 442q-6-24 3-58M500 441q2-20-4-50" stroke="#4b447c" stroke-width="1.5" fill="none"/>' + star(460, 414, 11, "#8279bd") + star(460, 414, 6, "#d9b06a"))
    for x in (374, 526):
        a('<g filter="url(#sh2)">' + rect(x, 322, x + 22, 344, "url(#oak)", 2) + "</g>" + f'<circle cx="{x + 11}" cy="333" r="6.5" fill="#efe3cc"/><circle cx="{x + 11}" cy="333" r="2.5" fill="#fffaf0"/>')
    a('<g filter="url(#sh)">' + rect(586, 318, 634, 398, "#8b6b4c", 2) + "</g>" + '<path d="M610 318v80M606 352v12M614 352v12" stroke="#5e462f" stroke-width="1.5"/>')
    a('<g filter="url(#sh)">' + rect(270, 430, 330, 460, "url(#oak)", 2) + "</g>" + rect(284, 436, 312, 452, "#2b3648", 2) + rect(287, 438, 309, 449, "#5a7ea3", 1))
    a('<g filter="url(#sh2)"><circle cx="300" cy="418" r="10" fill="#6f8ba6"/></g>' + plant(612, 466, 18, 11))
    a("</svg>")
    return "".join(o)


def walls(fill):
    """All walls as rectangles (the openings are the gaps between them)."""
    r = [(24, 24, 640, 30), (24, 24, 30, 496),                          # north, west
         (634, 24, 640, 74), (634, 242, 640, 496),                      # east (glass wall between)
         (24, 490, 112, 496), (168, 490, 640, 496),                     # south (entrance door between)
         (256, 24, 264, 150), (256, 214, 264, 262), (256, 302, 264, 366), (256, 414, 264, 496),
         (24, 246, 264, 254), (256, 308, 640, 316)]
    return "".join(rect(*w, fill) for w in r)


def wall_mask():
    glass = rect(634, 74, 640, 242, "#fff") + rect(112, 490, 168, 496, "#fff")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{HGT}"><rect width="100%" height="100%" fill="#000"/>'
            + walls("#fff") + glass + "</svg>")


def house_lines():
    """Walls and drawing lines on a transparent sheet (always a little visible)."""
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{HGT}" viewBox="0 0 {W} {HGT}"><defs>'
         '<filter id="wsh" x="-10%" y="-10%" width="120%" height="125%"><feMorphology in="SourceAlpha" operator="dilate" radius=".8" result="d"/><feFlood flood-color="#8fb6d8"/><feComposite in2="d" operator="in" result="e"/>'
         '<feDropShadow in="SourceGraphic" dx="0" dy="3" stdDeviation="4" flood-color="#000" flood-opacity=".6" result="s"/><feMerge><feMergeNode in="s"/><feMergeNode in="e"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>']
    a = o.append
    a('<g filter="url(#wsh)">' + walls("#22304a") + "</g>")
    # glass wall and windows
    a(rect(635, 74, 639, 242, "#3f7f98") + '<path d="M637 74v168" stroke="#a9e6f5" stroke-width="1"/><path d="M634 158h6" stroke="#cfeaf5" stroke-width="2"/>')
    for x1, x2, y in ((110, 210, 27), (330, 390, 27), (510, 580, 27), (300, 360, 493), (540, 600, 493)):
        a(rect(x1, y - 3, x2, y + 3, "#2d5269") + f'<path d="M{x1} {y}H{x2}" stroke="#8fd0e4" stroke-width="1"/>')
    a(rect(24, 330, 30, 400, "#2d5269") + '<path d="M27 330v70" stroke="#8fd0e4" stroke-width="1"/>')
    # inside door swings: thin arcs, like on an architect's plan
    a('<g fill="none" stroke="#8fb6d8" stroke-width=".8" stroke-opacity=".55"><path d="M264 366h46M310 366a48 48 0 0 1-46 48" stroke-dasharray="3 3"/></g>')
    # dimension lines around the plan
    a('<g stroke="#5d7ea3" stroke-width=".7" stroke-opacity=".7" fill="none"><path d="M24 13H640M24 9v8M260 9v8M640 9v8M13 24V496M9 24h8M9 250h8M9 496h8"/></g>')
    a("</svg>")
    return "".join(o)
