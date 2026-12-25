"""art_devices.py - our drawings of the eleven devices, written as SVG text.

SCENES    background pictures that can be re-lit: draw(lights_on) -> SVG.
          bake.py draws them once dark and once per lamp; the difference is
          what that lamp adds. Lamps are drawn white, the app picks the color.
SPRITES   the parts that move (robot, fan, bolt, curtain pleat ...).
MAPS      gauges, trail and water level: revealed little by little.
"""

import math
import random

from smart_ui.bake.art_house import DEFS, house_albedo, plant, rect, star
from smart_ui import house_map as H

W, HGT = 440, 260          # every device picture uses this sheet

COMMON = DEFS + """
<linearGradient id="wall" x2="0" y2="1"><stop stop-color="#1a2743"/><stop offset="1" stop-color="#111b31"/></linearGradient>
<linearGradient id="white" x2="0" y2="1"><stop stop-color="#f3f6fa"/><stop offset=".55" stop-color="#d5dde7"/><stop offset="1" stop-color="#a7b4c4"/></linearGradient>
<linearGradient id="metal" x2="1"><stop stop-color="#7e8da1"/><stop offset=".25" stop-color="#d9e1ea"/><stop offset=".6" stop-color="#a9b6c6"/><stop offset="1" stop-color="#69778b"/></linearGradient>
<linearGradient id="dark" x2="0" y2="1"><stop stop-color="#33425c"/><stop offset="1" stop-color="#1b2740"/></linearGradient>
<linearGradient id="body" x2="1" y2="1"><stop stop-color="#e9eef4"/><stop offset=".5" stop-color="#c3cdd9"/><stop offset="1" stop-color="#8f9db0"/></linearGradient>
<linearGradient id="glassy" x2="1" y2="1"><stop stop-color="#fff" stop-opacity=".5"/><stop offset=".35" stop-color="#fff" stop-opacity=".06"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<radialGradient id="spot" cx=".5" cy=".3" r=".75"><stop stop-color="#3a527c" stop-opacity=".75"/><stop offset="1" stop-color="#3a527c" stop-opacity="0"/></radialGradient>
<radialGradient id="halo"><stop stop-color="#fff" stop-opacity=".95"/><stop offset=".3" stop-color="#fff" stop-opacity=".4"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
<linearGradient id="beam" x2="0" y2="1"><stop stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<filter id="deep" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="9" stdDeviation="9" flood-color="#000" flood-opacity=".5"/></filter>
<filter id="soft" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="5"/></filter>
<filter id="soft2" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="1.6"/></filter>
<filter id="soft12" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="13"/></filter>
"""


def svg(body, w=W, h=HGT):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f"<defs>{COMMON}</defs>{body}</svg>")


def studio(floor=214, w=W, h=HGT):
    """The dark wall and floor behind most devices, with fine panel lines."""
    o = [rect(0, 0, w, h, "url(#wall)"), rect(0, 0, w, floor, "url(#spot)")]
    o.append(f'<path d="M0 {floor - 9}H{w}" stroke="#2e4165" stroke-width="1"/>')
    for x in range(40, w, 120):
        o.append(f'<rect x="{x - 24}" y="16" width="104" height="{floor - 42}" fill="none" stroke="#2b3d60" stroke-width=".8" opacity=".7"/>')
    o.append(rect(0, floor, w, h, "#0c1426") + f'<path d="M0 {floor}H{w}" stroke="#3a5078" stroke-width="1"/>')
    return "".join(o)


# =================================================================== scenes

def ac(on):
    o = [studio(300)]
    if "air" in on:
        o.append('<path d="M96 96H344L392 250H48Z" fill="url(#beam)" filter="url(#soft12)"/>')
    o.append('<g filter="url(#deep)">' + rect(72, 22, 368, 92, "url(#white)", 15) + "</g>")
    o.append(rect(72, 22, 368, 50, "#fff", 14, 'opacity=".35"') + '<path d="M84 67H356" stroke="#93a2b5" stroke-width=".9"/>')
    o.append(rect(90, 73, 350, 87, "#1b2740", 6) + '<path d="M96 80H344" stroke="#4b5e7d" stroke-width="1.5"/>')
    if "air" in on:
        o.append(rect(92, 84, 348, 88, "#fff", 2) + rect(92, 78, 348, 94, "#fff", 6, 'filter="url(#soft)" opacity=".55"'))
    o.append(rect(292, 34, 352, 59, "#101a2d", 6) + star(93, 45, 7, "none", "#8395ab", 1))
    return "".join(o)


ROOM_ZOOM, VAC_H = 440 / 370, 330       # the living room of the house plan, bigger


def vacuum(on):
    """The real living room of the plan, so the robot drives in the same place."""
    plan = house_albedo().split(">", 1)[1]                  # without its own <svg ...>
    x1, y1, x2, _ = H.ROOMS["LIVING"]
    o = [f'<svg width="{W}" height="{VAC_H}" viewBox="{x1} {y1} {x2 - x1} {VAC_H / ROOM_ZOOM:.3f}">{plan}', rect(0, 0, W, VAC_H, "#0b1428", 0, 'opacity=".5"')]
    if "dock" in on:
        x, y = [(p - q) * ROOM_ZOOM for p, q in zip(H.PLACES["VACUUM"], (x1, y1))]
        o.append(f'<circle cx="{x}" cy="{y - 8}" r="38" fill="url(#halo)" opacity=".7"/>' + rect(x - 8, 10, x + 8, 13, "#fff", 1))
    return "".join(o)


def washer(on):
    o = [studio(236)]
    o.append('<ellipse cx="124" cy="241" rx="104" ry="8" fill="#000" opacity=".55" filter="url(#soft)"/>')
    o.append('<g filter="url(#deep)">' + rect(24, 14, 224, 238, "url(#body)", 13) + "</g>" + rect(24, 14, 224, 238, "none", 13, 'stroke="#fff" stroke-opacity=".5"'))
    o.append(rect(34, 24, 214, 56, "#17223a", 7) + rect(34, 24, 214, 40, "#fff", 7, 'opacity=".05"'))
    o.append('<circle cx="194" cy="40" r="11" fill="url(#metal)" filter="url(#sh2)"/><path d="M194 32v6" stroke="#17223a" stroke-width="1.8"/>')
    o.append('<circle cx="124" cy="144" r="78" fill="url(#metal)" filter="url(#sh)"/><circle cx="124" cy="144" r="69" fill="#22304a"/><circle cx="124" cy="144" r="62" fill="#0b1322"/>')
    o.append(rect(196, 136, 206, 152, "#22304a", 4) + '<path d="M40 226H208" stroke="#8291a5" stroke-width="1"/>')
    if "drum" in on:
        o.append('<circle cx="124" cy="144" r="62" fill="url(#halo)" opacity=".5"/>')
        o.append('<circle cx="124" cy="144" r="73.5" fill="none" stroke="#fff" stroke-width="2.6"/><circle cx="124" cy="144" r="74" fill="none" stroke="#fff" stroke-width="9" opacity=".3" filter="url(#soft2)"/>')
    return "".join(o)


def lock(on):
    """A close look at the edge of the entrance door: door left, frame right."""
    w, h = 206, 330
    o = [rect(0, 0, w, h, "#0c1426")]
    o.append(rect(0, 0, 132, h, "#5b4632") + "".join(rect(0, y, 132, y + 64, "#6a523b" if (y // 66) % 2 else "#614a35") for y in range(0, h, 66)))
    o.append(rect(0, 0, 132, h, "#fff", 0, 'filter="url(#grain)" opacity=".3"') + rect(120, 0, 132, h, "#3e2f21"))
    for y in (57, 273):
        o.append(star(50, y, 30, "none", "#8c6c48", 1.4) + star(50, y, 20, "#54402d", "#8c6c48", 1) + star(50, y, 9, "#8c6c48"))
    o.append(rect(152, 0, w, h, "#24324d") + rect(152, 0, 162, h, "#3a4d70") + '<path d="M152 0V330" stroke="#7e9cc4" stroke-width="1"/>')
    o.append(rect(152, 128, 168, 202, "url(#metal)", 2) + rect(153, 146, 168, 184, "#0a101c", 2))                       # strike plate
    o.append('<g filter="url(#deep)">' + rect(18, 84, 104, 246, "url(#dark)", 22) + rect(18, 84, 104, 246, "none", 22, 'stroke="#6b84a8" stroke-width="1.2"') + "</g>")
    o.append('<circle cx="61" cy="128" r="27" fill="#0d1628"/><circle cx="61" cy="128" r="27" fill="none" stroke="#455a7c" stroke-width="1"/>')
    o.append('<g filter="url(#sh)">' + rect(51, 196, 118, 214, "url(#metal)", 9) + '<circle cx="61" cy="205" r="14" fill="url(#metal)"/></g>')
    if "ring" in on:
        o.append('<circle cx="61" cy="128" r="22" fill="none" stroke="#fff" stroke-width="3"/><circle cx="61" cy="128" r="22" fill="none" stroke="#fff" stroke-width="13" opacity=".45" filter="url(#soft)"/>')
        o.append('<circle cx="61" cy="150" r="95" fill="url(#halo)" opacity=".28"/>' + rect(152, 128, 156, 202, "#fff", 2, 'opacity=".55"'))
    return "".join(o)


def tv(on):
    o = [studio(212)]
    if "glow" in on:
        o.append('<ellipse cx="220" cy="104" rx="205" ry="118" fill="url(#halo)" opacity=".62"/>' + rect(60, 214, 380, 260, "#fff", 0, 'opacity=".22" filter="url(#soft12)"'))
    o.append('<g filter="url(#deep)">' + rect(46, 204, 394, 230, "#5a4330", 4) + rect(46, 204, 394, 208, "#8a6a4c", 2) + "</g>")
    o.append("".join(f'<path d="M{x} 212V228" stroke="#3d2d20" stroke-width="1.6"/>' for x in range(64, 384, 8)))
    o.append(rect(196, 188, 244, 206, "#1a2438", 2) + rect(172, 202, 268, 206, "#2b3a55", 2))
    o.append('<g filter="url(#deep)">' + rect(76, 12, 364, 192, "#070b14", 7) + rect(76, 12, 364, 192, "none", 7, 'stroke="#5d7396" stroke-width="1.6"') + "</g>")
    o.append(rect(82, 18, 358, 180, "#0b111e", 2) + '<path d="M82 18H250L170 180H82Z" fill="#fff" opacity=".035"/>')
    o.append(plant(410, 196, 22, 3) + rect(400, 200, 420, 212, "#b9b2a4", 3) if "glow" not in on else plant(410, 196, 22, 3) + rect(400, 200, 420, 212, "#e4dfd4", 3))
    return "".join(o)


def curtain(on):
    o = [rect(0, 0, W, HGT, "url(#wall)")]
    if "day" in on:
        o.append(rect(0, 0, W, HGT, "#fff", 0, 'opacity=".10"') + '<ellipse cx="220" cy="110" rx="250" ry="150" fill="url(#halo)" opacity=".34"/>')
    o.append(rect(0, 224, W, HGT, "#231d22") + '<path d="M0 224H440" stroke="#4a5f86"/>')
    if "day" in on:
        o.append('<path d="M96 224H344L410 260H30Z" fill="#fff" opacity=".5" filter="url(#soft2)"/>')
    # the view: pale sky, Atlas mountains, garden wall and palms
    o.append('<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#5f9fcf"/><stop offset=".62" stop-color="#cfe6f0"/><stop offset="1" stop-color="#f4e3c8"/></linearGradient><clipPath id="win"><rect x="84" y="30" width="272" height="172"/></clipPath></defs>')
    o.append('<g clip-path="url(#win)">' + rect(84, 30, 356, 202, "url(#sky)") + '<circle cx="290" cy="74" r="38" fill="url(#halo)" opacity=".7"/><circle cx="290" cy="74" r="12" fill="#fff8e4"/>')
    o.append('<path d="M84 142L118 118L140 130L176 98L206 124L226 112L262 138L300 116L356 146V202H84Z" fill="#8fa9c4"/><path d="M176 98L190 110L182 112L172 108L163 111ZM300 116L312 124L303 125L292 122Z" fill="#fff"/>')
    o.append('<path d="M84 160Q150 142 220 158T356 154V202H84Z" fill="#7ea27d"/><path d="M84 176H356V202H84Z" fill="#c78a62"/><path d="M84 176H356" stroke="#e8b48c" stroke-width="2"/>')
    for x, y, s in ((128, 170, 1), (326, 168, .8)):
        o.append(f'<g transform="translate({x} {y}) scale({s})"><path d="M0 12Q3-10-1-32" stroke="#6b5038" stroke-width="4" fill="none"/>'
                 + "".join(f'<path d="M-1-32Q{14 * math.cos(math.radians(a)):.1f} {-44 + 8 * math.sin(math.radians(a)):.1f} {27 * math.cos(math.radians(a)):.1f} {-32 + 17 * math.sin(math.radians(a)):.1f}" stroke="#3f7a57" stroke-width="4" stroke-linecap="round" fill="none"/>' for a in range(-10, 360, 40)) + "</g>")
    o.append("</g>")
    o.append('<g fill="none" stroke="#dfe7f0" stroke-width="6">' + rect(84, 30, 356, 202, "none") + '<path d="M220 30V202" stroke-width="4.5"/><path d="M84 88H356" stroke-width="2.5"/></g>' + rect(84, 30, 356, 202, "none", 0, 'stroke="#7f92ab" stroke-width="1"'))
    o.append('<g filter="url(#sh2)">' + rect(74, 203, 366, 211, "#cfd9e4", 1) + "</g>")
    if "day" not in on:
        o.append("")
    return "".join(o)


def purifier(on):
    o = [studio(232)]
    if "ring" in on:
        o.append('<circle cx="122" cy="112" r="150" fill="url(#halo)" opacity=".38"/>')
    o.append('<ellipse cx="122" cy="238" rx="84" ry="8" fill="#000" opacity=".55" filter="url(#soft)"/>')
    o.append('<g filter="url(#deep)">' + rect(42, 14, 202, 236, "url(#body)", 26) + "</g>" + rect(42, 14, 202, 236, "none", 26, 'stroke="#fff" stroke-opacity=".5"'))
    o.append('<circle cx="122" cy="98" r="70" fill="#a4b1c2"/><circle cx="122" cy="98" r="67" fill="#1a263e"/><circle cx="122" cy="98" r="62" fill="#0d1526"/>')
    for i in range(11):
        o.append(rect(64 + i * 11, 190, 69 + i * 11, 222, "#5f6f86", 2.5))
    if "ring" in on:
        o.append('<circle cx="122" cy="98" r="68.5" fill="none" stroke="#fff" stroke-width="3"/><circle cx="122" cy="98" r="68.5" fill="none" stroke="#fff" stroke-width="12" opacity=".4" filter="url(#soft2)"/>')
        o.append('<circle cx="122" cy="98" r="60" fill="url(#halo)" opacity=".25"/>')
    return "".join(o)


def fridge(on):
    o = [studio(238)]
    o.append('<ellipse cx="116" cy="243" rx="88" ry="8" fill="#000" opacity=".55" filter="url(#soft)"/>')
    if "inside" in on:
        o.append('<ellipse cx="120" cy="140" rx="175" ry="135" fill="url(#halo)" opacity=".42"/><path d="M46 240H190L250 260H10Z" fill="#fff" opacity=".35" filter="url(#soft2)"/>')
    o.append('<g filter="url(#deep)">' + rect(42, 10, 190, 240, "url(#metal)", 9) + "</g>" + rect(50, 18, 182, 232, "#43546d", 5))
    lit = "inside" in on
    o.append(rect(54, 22, 178, 228, "#e9f2fa" if lit else "#4a5c77", 4))
    for y in (76, 126, 176):
        o.append(rect(54, y, 178, y + 3.4, "#b6cfe0" if lit else "#6d829f") + rect(54, y + 3.4, 178, y + 9, "#000", 0, 'opacity=".12"'))
    o.append(rect(64, 42, 77, 76, "#f7f9fc", 2) + rect(64, 50, 77, 60, "#3a86b8") + rect(64, 38, 74, 42, "#3a86b8", 1))                 # milk
    o.append(rect(84, 34, 92, 76, "#4f8a55", 4) + rect(86, 28, 90, 36, "#c9a24e", 1) + rect(97, 46, 118, 76, "#d98a3d", 4) + rect(97, 43, 118, 49, "#e9d9b8", 2))
    o.append('<circle cx="138" cy="66" r="10" fill="#d1503f"/><circle cx="156" cy="67" r="9" fill="#e0a03a"/><path d="M138 56q2-5 6-5" stroke="#4d8a4d" stroke-width="2" fill="none"/>')
    o.append('<path d="M62 126V108L96 98V126Z" fill="#edc04f"/><circle cx="76" cy="115" r="3" fill="#cf9f35"/><circle cx="87" cy="111" r="2.4" fill="#cf9f35"/>')
    o.append(rect(106, 108, 134, 126, "#9fb7cf", 4) + rect(104, 104, 136, 109, "#5b7fa6", 2) + rect(142, 100, 168, 126, "#c4dfe9", 5) + rect(144, 112, 166, 124, "#c95a5a", 4))
    o.append('<ellipse cx="90" cy="165" rx="24" ry="12" fill="#3f8a4f"/><ellipse cx="80" cy="160" rx="12" ry="9" fill="#67ad63"/><ellipse cx="99" cy="159" rx="12" ry="9" fill="#7dbd6d"/>')
    o.append("".join(f'<circle cx="{x}" cy="{y}" r="5.4" fill="#7b4a93"/>' for x, y in ((136, 170), (146, 170), (156, 170), (141, 162), (151, 162), (146, 154))))
    o.append(rect(60, 186, 114, 222, "#c9deea" if lit else "#5b6f8c", 4, 'opacity=".8"') + rect(119, 186, 172, 222, "#c9deea" if lit else "#5b6f8c", 4, 'opacity=".8"'))
    o.append('<path d="M70 212l14-14M80 214l16-15" stroke="#e58a3c" stroke-width="6" stroke-linecap="round"/><circle cx="136" cy="210" r="7" fill="#c94f4f"/><circle cx="152" cy="211" r="7" fill="#c94f4f"/>')
    if lit:
        o.append(rect(54, 22, 178, 26, "#fff", 2) + rect(54, 22, 178, 120, "url(#beam)"))
    return "".join(o)


def porch():
    """What the doorbell camera sees (272 x 196)."""
    o = ['<defs><linearGradient id="dusk" x2="0" y2="1"><stop stop-color="#7fb2d6"/><stop offset="1" stop-color="#e9dcc6"/></linearGradient></defs>', rect(0, 0, 272, 196, "url(#dusk)")]
    o.append('<path d="M0 104L52 82L90 98L140 72L190 98L230 84L272 100V130H0Z" fill="#8ea7c0"/>' + rect(0, 112, 272, 150, "#c08a66") + rect(0, 110, 272, 114, "#dfae86"))
    o.append('<path d="M96 150V92Q136 52 176 92V150" fill="#7fb2d6"/><path d="M96 150V92Q136 52 176 92V150" fill="none" stroke="#e9d9bd" stroke-width="7"/>' + rect(100, 122, 172, 150, "#7d9a76"))
    o.append('<path d="M100 150H172L250 196H22Z" fill="#a9b3bf"/><path d="M88 158H184M70 170H203M46 184H227" stroke="#7d8896" stroke-width="1.2"/>' + '<path d="M0 150H100L22 196H0ZM172 150H272V196H250Z" fill="#6f9a72"/>')
    o.append(plant(38, 152, 30, 3, False) + rect(26, 154, 50, 178, "#c46f4a", 4) + plant(236, 152, 30, 8, False) + rect(224, 154, 248, 178, "#c46f4a", 4))
    return "".join(o)


def doorbell(on):
    o = [rect(0, 0, W, HGT, "url(#wall)"), rect(0, 0, W, HGT, "url(#spot)")]
    for y in range(0, HGT, 26):
        o.append(f'<path d="M306 {y}H440" stroke="#24365a" stroke-width="1"/>' + "".join(f'<path d="M{x + (y // 26 % 2) * 24} {y}v26" stroke="#24365a" stroke-width="1"/>' for x in range(306, 440, 48)))
    o.append('<g filter="url(#deep)">' + rect(12, 12, 296, 220, "#0a1120", 9) + "</g>" + rect(12, 12, 296, 220, "none", 9, 'stroke="#46608a" stroke-width="1"'))
    if "ring" in on:
        o.append('<circle cx="370" cy="160" r="120" fill="url(#halo)" opacity=".5"/>')
    o.append('<g filter="url(#deep)">' + rect(334, 30, 406, 222, "url(#dark)", 30) + rect(334, 30, 406, 222, "none", 30, 'stroke="#7f97ba" stroke-width="1.3"') + "</g>")
    o.append('<circle cx="370" cy="74" r="23" fill="#070c16" stroke="#4e6488" stroke-width="1.5"/><circle cx="370" cy="74" r="14" fill="#0f1c33"/><circle cx="370" cy="74" r="8" fill="#1d3a63"/><circle cx="365" cy="68" r="3.5" fill="#cfe6ff" opacity=".8"/>')
    o.append("".join(f'<circle cx="{358 + 6 * i}" cy="112" r="1.3" fill="#8ba2c4"/>' for i in range(5)))
    o.append('<circle cx="370" cy="162" r="28" fill="url(#metal)" filter="url(#sh2)"/><circle cx="370" cy="162" r="24" fill="#1a2742"/>')
    o.append('<path d="M370 149c-6 0-9 4.5-9 10v6l-3 4.500h24l-3-4.500v-6c0-5.5-3-10-9-10zM366.5 172a3.5 3.5 0 0 0 7 0z" fill="#dbe7f5"/>')
    if "ring" in on:
        o.append('<circle cx="370" cy="162" r="27" fill="none" stroke="#fff" stroke-width="3.5"/><circle cx="370" cy="162" r="27" fill="none" stroke="#fff" stroke-width="12" opacity=".5" filter="url(#soft2)"/>')
    return "".join(o)


def sprinkler(on):
    rnd = random.Random(2)
    wet = "wet" in on
    o = ['<defs><linearGradient id="nsky" x2="0" y2="1"><stop stop-color="#101a36"/><stop offset="1" stop-color="#2a4668"/></linearGradient><linearGradient id="grass" x2="0" y2="1"><stop stop-color="#2f6a4c"/><stop offset="1" stop-color="#17382f"/></linearGradient></defs>']
    o.append(rect(0, 0, W, HGT, "url(#nsky)") + "".join(f'<circle cx="{rnd.uniform(0, W):.0f}" cy="{rnd.uniform(0, 80):.0f}" r="{rnd.uniform(.4, 1.1):.1f}" fill="#cfe0f5" opacity=".7"/>' for _ in range(34)))
    o.append('<path d="M0 156L60 128L110 146L170 112L230 142L300 118L360 144L440 122V190H0Z" fill="#1d3152"/>' + rect(0, 148, W, 188, "#6b4b3f") + rect(0, 146, W, 151, "#a07459"))
    for x in range(20, W, 70):
        o.append(star(x, 168, 11, "none", "#8d6450", 1.2))
    o.append(rect(0, 184, W, HGT, "url(#grass)"))
    if wet:
        o.append('<ellipse cx="220" cy="222" rx="200" ry="30" fill="url(#halo)" opacity=".42"/>' + "".join(f'<ellipse cx="{rnd.uniform(50, 390):.0f}" cy="{rnd.uniform(200, 250):.0f}" rx="{rnd.uniform(3, 10):.1f}" ry="1" fill="#fff" opacity=".7"/>' for _ in range(50)))
    for _ in range(420):
        x, y = rnd.uniform(0, W), rnd.uniform(188, HGT + 6)
        o.append(f'<path d="M{x:.1f} {y:.1f}q{rnd.uniform(-2, 2):.1f} -5 {rnd.uniform(-3, 3):.1f} -{rnd.uniform(6, 11):.1f}" stroke="{rnd.choice(["#3f8a5c", "#2f7350", "#57a56f"])}" stroke-width="1.1" fill="none"/>')
    for x, y, r, s in ((30, 184, 40, 1), (410, 186, 44, 3), (92, 192, 22, 5), (352, 194, 20, 6)):
        o.append(plant(x, y, r, s, False))
    for x in (66, 118, 140, 322, 374, 296):
        y = rnd.uniform(196, 206)
        o.append(f'<path d="M{x} {y + 14}Q{x + 2} {y + 4} {x} {y}" stroke="#4d9464" stroke-width="2" fill="none"/>' + star(x, y - 2, 6.5, rnd.choice(["#e59ac0", "#f0cd7a", "#b99be8"])) + f'<circle cx="{x}" cy="{y - 2}" r="2" fill="#fff4d6"/>')
    o.append('<ellipse cx="220" cy="232" rx="22" ry="5" fill="#000" opacity=".4"/>' + rect(215, 198, 225, 232, "url(#metal)", 2) + rect(206, 188, 234, 200, "url(#dark)", 5) + rect(211, 184, 229, 190, "url(#metal)", 3) + rect(208, 192, 232, 194, "#5fe3e6", 1))
    return "".join(o)


# device id: (width, height, draw function, the lamps of the scene)
SCENES = {
    "ac": (W, HGT, ac, ["air"]), "vacuum": (W, VAC_H, vacuum, ["dock"]), "washer": (W, HGT, washer, ["drum"]),
    "lock": (206, 330, lock, ["ring"]), "tv": (W, HGT, tv, ["glow"]), "curtain": (W, HGT, curtain, ["day"]),
    "purifier": (W, HGT, purifier, ["ring"]), "fridge": (W, HGT, fridge, ["inside"]),
    "doorbell": (W, HGT, doorbell, ["ring"]), "sprinkler": (W, HGT, sprinkler, ["wet"]),
    "porch": (272, 196, lambda on: porch(), []),
}


# ------------------------------------------------ the four rooms of LIGHT --

ROOM_W, ROOM_H, BULB = 262, 116, (131, 38)


def room(name):
    """A room seen from the front in plain light; bake.py adds the lamp."""
    o = [rect(0, 0, 262, 92, "#8794a8")]
    for x in range(10, 262, 62):
        o.append(rect(x, 10, x + 54, 78, "none", 0, 'stroke="#a3afc1" stroke-width="1"'))
    o.append(rect(0, 92, 262, 116, "#8d6b4d") + rect(0, 87, 262, 92, "#c3ccd8"))
    a = o.append
    if name == "LIVING":
        a(rect(24, 18, 66, 54, "#e6dcc8") + star(45, 36, 14, "#2d7f86") + star(45, 36, 8, "#d9a65a"))
        a('<g filter="url(#sh2)">' + rect(76, 60, 188, 98, "#4d6a88", 9) + rect(68, 70, 86, 102, "#5b7a9a", 7) + rect(178, 70, 196, 102, "#5b7a9a", 7) + rect(86, 78, 178, 96, "#6a8aab", 5) + rect(92, 66, 112, 84, "#d08a48", 4) + "</g>")
        a(plant(226, 74, 24, 3, False) + rect(217, 80, 235, 102, "#c9c2b4", 3))
    elif name == "KITCHEN":
        a(rect(0, 14, 88, 44, "#5d7f8c", 2) + '<path d="M44 14V44" stroke="#466570"/>' + rect(176, 14, 262, 44, "#5d7f8c", 2) + '<path d="M219 14V44" stroke="#466570"/>')
        a('<g filter="url(#sh2)">' + rect(0, 68, 262, 104, "#e4e8ee") + rect(0, 64, 262, 70, "#a87c50") + "</g>" + "".join(rect(x, 74, x + 38, 101, "none", 1, 'stroke="#aab5c3"') for x in range(6, 250, 43)))
        a(rect(30, 52, 48, 65, "#c94f4f", 3) + rect(56, 46, 62, 65, "#4f8a55", 2) + '<ellipse cx="206" cy="63" rx="17" ry="5" fill="#d9b06a"/><circle cx="200" cy="58" r="5" fill="#d1503f"/><circle cx="210" cy="58" r="5" fill="#7fb04f"/>')
    elif name == "BEDROOM":
        a('<g filter="url(#sh2)">' + rect(62, 50, 200, 88, "#7a5a3e", 5) + rect(70, 74, 192, 104, "#eef1f5", 6) + rect(84, 64, 124, 82, "#fff", 6) + rect(138, 64, 178, 82, "#fff", 6) + rect(68, 84, 194, 106, "#6a61a3", 5) + "</g>" + star(131, 95, 7, "#d9b06a"))
        for x in (30, 208):
            a(rect(x, 78, x + 24, 102, "#a87c50", 2) + rect(x + 9, 68, x + 15, 78, "#d9b06a") + f'<path d="M{x + 5} 68L{x + 9} 56H{x + 15}L{x + 19} 68Z" fill="#f0e4cd"/>')
    else:
        a(rect(98, 22, 164, 92, "#6b4d35", 3) + rect(103, 27, 159, 92, "#8c6748", 2) + star(131, 58, 17, "none", "#5a3f2a", 1.6) + star(131, 58, 9, "#5a3f2a") + '<circle cx="152" cy="64" r="2.6" fill="#e8c67c"/>')
        a('<g filter="url(#sh2)">' + rect(186, 66, 246, 71, "#a87c50") + rect(190, 71, 194, 102, "#8c6748") + rect(238, 71, 242, 102, "#8c6748") + "</g>" + '<ellipse cx="216" cy="40" rx="15" ry="19" fill="#c6d9e8" stroke="#d9b06a" stroke-width="2.5"/>')
        a(plant(42, 76, 22, 5, False) + rect(33, 80, 51, 102, "#2d7f86", 3) + "".join(star(x, 104, 9, "#4b7f8c") for x in range(8, 262, 24)))
    return "".join(o)


def bulb_lines(lit):
    """The pendant lamp of a room (always visible)."""
    x, y = BULB
    glass = "#ffffff" if lit else "#2a3852"
    return (f'<path d="M{x} 0V{y - 13}" stroke="#2c3a54" stroke-width="1.6"/>' + rect(x - 5, y - 15, x + 5, y - 7, "url(#metal)", 2)
            + f'<circle cx="{x}" cy="{y + 1}" r="10" fill="{glass}"/>')


# ================================================================== sprites

def robot(size=48):
    r = size / 2 - 3
    return (f'<g transform="translate({size / 2} {size / 2})"><circle r="{r}" fill="#000" opacity=".45" cy="1.5" filter="url(#soft2)"/>'
            f'<circle r="{r * .94}" fill="url(#body)"/><path d="M{r * .45:.1f} {-r * .83:.1f}A{r * .94:.1f} {r * .94:.1f} 0 0 1 {r * .45:.1f} {r * .83:.1f}" fill="none" stroke="#24324d" stroke-width="{r * .16:.1f}"/>'
            f'<circle r="{r * .62}" fill="#31415c"/><circle r="{r * .34}" fill="#141d30" cx="{-r * .12:.1f}"/><circle r="{r * .22}" fill="#5fe3e6" cx="{-r * .12:.1f}"/>'
            f'<circle r="{r * .07}" cx="{r * .44:.1f}" fill="#fff"/></g>')


def fan(size, turn, blades=7, color="#a9c3dc"):
    r = size / 2 - 1
    o = [f'<g transform="translate({size / 2} {size / 2}) rotate({turn})">']
    for i in range(blades):
        o.append(f'<path d="M0 {-r * .16:.1f}C{r * .42:.1f} {-r * .5:.1f} {r * .5:.1f} {-r * .82:.1f} {r * .2:.1f} {-r * .97:.1f}C{r * .02:.1f} {-r * .75:.1f} {-r * .1:.1f} {-r * .42:.1f} 0 {-r * .16:.1f}Z" '
                 f'fill="{color}" opacity=".82" transform="rotate({360 / blades * i:.2f})"/>')
    return "".join(o) + f'<circle r="{r * .2:.1f}" fill="url(#metal)"/><circle r="{r * .09:.1f}" fill="#22304a"/></g>'


def grille(size):
    c = size / 2
    o = [f'<circle cx="{c}" cy="{c}" r="{c - 1 - k * 9.6:.1f}" fill="none" stroke="#6f83a1" stroke-width="1" opacity=".55"/>' for k in range(6)]
    o += [f'<path d="M{c} {c}L{c + (c - 1) * math.cos(math.radians(a)):.1f} {c + (c - 1) * math.sin(math.radians(a)):.1f}" stroke="#6f83a1" stroke-width="1" opacity=".4"/>' for a in range(0, 360, 30)]
    return "".join(o) + f'<path d="M{c * .3} {c * .62}A{c * .82} {c * .82} 0 0 1 {c * 1.25} {c * .22}" stroke="#fff" stroke-width="5" opacity=".13" fill="none" stroke-linecap="round"/>'


def drum(size, turn, fast=False):
    """Inside of the washer: holes, 3 paddles and laundry."""
    c = size / 2
    r = c - 1
    o = [f'<g transform="translate({c} {c})"><circle r="{r}" fill="#2a3a57"/><circle r="{r}" fill="url(#spot)"/><g transform="rotate({turn})">']
    for k in range(3):
        o.append(f'<g transform="rotate({120 * k})">')
        for i, q in enumerate((.88, .74, .6, .46, .32)):
            for a in range(0, 120, 15 if q > .5 else 24):
                x, y = r * q * math.cos(math.radians(a)), r * q * math.sin(math.radians(a))
                o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.1" fill="#101a2d"/>')
        o.append(f'<path d="M{r * .6:.1f} -4.500H{r - 1:.1f}V4.500H{r * .6:.1f}Q{r * .52:.1f} 0 {r * .6:.1f} -4.500Z" fill="#8fa3bd"/>')
        cloth = ["#d9784f", "#4fa3b5", "#e3d6bb"][k]
        if fast:                                 # spinning: laundry pressed on the wall
            o.append(f'<path d="M{r * .9 * math.cos(.25):.1f} {r * .9 * math.sin(.25):.1f}A{r * .9:.1f} {r * .9:.1f} 0 0 1 {r * .9 * math.cos(1.85):.1f} {r * .9 * math.sin(1.85):.1f}" stroke="{cloth}" stroke-width="{r * .2:.1f}" fill="none" stroke-linecap="round" opacity=".85"/>')
        else:
            o.append(f'<path d="M{r * .5:.1f} {r * .22:.1f}q{r * .26:.1f} {-r * .1:.1f} {r * .24:.1f} {r * .2:.1f}q{r * .06:.1f} {r * .26:.1f} {-r * .22:.1f} {r * .27:.1f}q{-r * .3:.1f} {r * .06:.1f} {-r * .26:.1f} {-r * .2:.1f}q{r * .02:.1f} {-r * .2:.1f} {r * .24:.1f} {-r * .27:.1f}z" fill="{cloth}"/>'
                     f'<path d="M{r * .42:.1f} {r * .42:.1f}q{r * .12:.1f} {-r * .1:.1f} {r * .24:.1f} 0" stroke="#000" stroke-opacity=".25" fill="none" stroke-width="1.5"/>')
        o.append("</g>")
    return "".join(o) + "</g></g>"


def glass(size):
    c = size / 2
    return (f'<circle cx="{c}" cy="{c}" r="{c - 1}" fill="url(#glassy)" opacity=".55"/><path d="M{c * .32:.1f} {c * .85:.1f}A{c * .74:.1f} {c * .74:.1f} 0 0 1 {c * 1.05:.1f} {c * .27:.1f}" '
            f'stroke="#fff" stroke-width="6" stroke-linecap="round" opacity=".38" fill="none"/><path d="M{c * 1.55:.1f} {c * 1.5:.1f}A{c * .78:.1f} {c * .78:.1f} 0 0 1 {c * 1.25:.1f} {c * 1.7:.1f}" stroke="#fff" stroke-width="3" stroke-linecap="round" opacity=".25" fill="none"/>')


def fridge_door(k):
    """The door leaf, k = 0 closed ... 5 wide open (turns around its right side)."""
    turn = math.radians([0, 22, 45, 66, 84, 100][k])
    x0, top, bottom, width = 190, 10, 240, 148
    x1 = x0 - width * math.cos(turn)
    lift = 26 * math.sin(turn)                      # the free edge comes towards us
    shade = ["url(#body)", "#c0cad7", "#aab6c6", "#98a6b8", "#8896aa", "#93a1b5"][k]
    o = [f'<path d="M{x0} {top}L{x1:.1f} {top - lift * .35:.1f}V{bottom + lift * .55:.1f}L{x0} {bottom}Z" fill="{shade}" stroke="#eef3f8" stroke-opacity=".6" stroke-width="1" stroke-linejoin="round"/>']

    def px(u):
        return x0 - width * u * math.cos(turn)
    if k < 4:
        a, b = px(.93), px(.89)
        o.append(f'<path d="M{a:.1f} 70V170" stroke="#5d6d84" stroke-width="{5 * math.cos(turn) + 1:.1f}" stroke-linecap="round"/><path d="M{b:.1f} 70V170" stroke="#eef3f8" stroke-width="1"/>')
        o.append(f'<path d="M{px(.74):.1f} 44H{px(.26):.1f}V88H{px(.74):.1f}Z" fill="#0e1729" stroke="#5d6d84" stroke-width="1"/>')
        o.append(star(px(.5), 206, 9 * math.cos(turn), "none", "#8494a9", 1))
    else:                                            # inside of the open door
        for y in (70, 130, 190):
            o.append(f'<path d="M{x0} {y}L{x1:.1f} {y + 4}V{y + 16}L{x0} {y + 11}Z" fill="#dce7f0" stroke="#7f90a6" stroke-width=".8"/>')
    return "".join(o)


def screen(n):
    """What the TV shows on channel n (276 x 162). Our own abstract pictures."""
    w, h = 276, 162
    c1, c2, c3 = {1: ("#0b2a5e", "#1f6bc4", "#7fd0ff"), 2: ("#0c3b2a", "#1f8a57", "#c8f58a"), 3: ("#1b1038", "#6a2f9c", "#f2a65a"),
                  4: ("#e8713a", "#f6b445", "#5ec7c0"), 5: ("#2a0d3a", "#b0337f", "#ffb0d8"), 6: ("#0d3b46", "#2f8f7a", "#d7efc0"),
                  7: ("#070d24", "#28418f", "#9fd8ff"), 8: ("#4a1c12", "#c9622d", "#ffd79a"), 9: ("#2e2a5c", "#e08a5a", "#ffe0a8")}[n]
    o = [f'<defs><linearGradient id="s" x2=".4" y2="1"><stop stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient><clipPath id="cl"><rect width="{w}" height="{h}" rx="2"/></clipPath></defs><g clip-path="url(#cl)">', rect(0, 0, w, h, "url(#s)")]
    rnd = random.Random(n)
    a = o.append
    if n == 1:                                       # news: turning globe of lines
        a('<g fill="none" stroke="#7fd0ff" stroke-width="1.2" opacity=".85"><circle cx="196" cy="74" r="52"/>' + "".join(f'<ellipse cx="196" cy="74" rx="{r}" ry="52"/>' for r in (12, 28, 42)) + "".join(f'<path d="M{196 - math.sqrt(52 ** 2 - d * d):.0f} {74 + d}H{196 + math.sqrt(52 ** 2 - d * d):.0f}"/>' for d in (-32, -12, 12, 32)) + "</g>")
        a(rect(0, 128, w, 146, "#0a1c40") + rect(0, 128, 54, 146, "#d8483f") + rect(64, 134, 200, 139, "#bcd8f5", 2) + rect(208, 134, 256, 139, "#5d86bb", 2))
    elif n == 2:                                     # sport: pitch lines and a ball's flight
        a("".join(rect(i * 46, 0, i * 46 + 23, h, "#fff", 0, 'opacity=".05"') for i in range(6)) + '<g fill="none" stroke="#eaffdf" stroke-width="2" opacity=".8"><path d="M138 0V162"/><circle cx="138" cy="81" r="34"/><path d="M0 40H42V122H0M276 40H234V122H276"/></g>')
        a('<path d="M40 130Q120 10 226 66" stroke="#c8f58a" stroke-width="2.5" stroke-dasharray="2 7" stroke-linecap="round" fill="none"/><circle cx="226" cy="66" r="8" fill="#fff"/>')
    elif n == 3:                                     # movies: desert night, projector beam
        a('<circle cx="206" cy="58" r="30" fill="#f9d9a0"/><circle cx="206" cy="58" r="52" fill="url(#halo)" opacity=".35"/><path d="M0 120Q60 84 130 112T276 98V162H0Z" fill="#4a1f63"/><path d="M0 140Q90 104 170 134T276 128V162H0Z" fill="#241033"/>')
        a('<g fill="#150820"><path d="M60 126l4-12 5 3 3-8 5 2 1 12 9 1-2 5zM100 122l3-9 5 2 2-6 4 2 1 9 7 1-2 4z"/></g>' + rect(0, 0, w, 14, "#05030a") + rect(0, 148, w, h, "#05030a"))
    elif n == 4:                                     # kids: friendly shapes
        a('<circle cx="70" cy="76" r="38" fill="#5ec7c0"/><circle cx="58" cy="68" r="6" fill="#16324a"/><circle cx="82" cy="68" r="6" fill="#16324a"/><path d="M54 86q16 15 32 0" stroke="#16324a" stroke-width="5" fill="none" stroke-linecap="round"/>')
        a(rect(130, 50, 182, 102, "#f25f5c", 10, 'transform="rotate(12 156 76)"') + '<path d="M228 44l32 58h-64z" fill="#ffe066" stroke="#ffe066" stroke-width="8" stroke-linejoin="round"/><path d="M0 138q34-20 69 0t69 0 69 0 69 0V162H0Z" fill="#fff" opacity=".5"/>')
    elif n == 5:                                     # music: equalizer
        for i in range(23):
            v = 18 + 92 * abs(math.sin(i * .62) * math.cos(i * .27 + .5))
            a(rect(14 + i * 11, 132 - v, 21 + i * 11, 132, c3 if i % 3 else "#fff", 3, 'opacity=".9"') + rect(14 + i * 11, 135, 21 + i * 11, 135 + v * .16, c3, 2, 'opacity=".3"'))
    elif n == 6:                                     # nature: hills and river
        a('<circle cx="64" cy="44" r="18" fill="#fdf3c7"/><path d="M0 92Q70 48 140 88T276 70V162H0Z" fill="#1f6f63"/><path d="M0 116Q80 84 160 114T276 104V162H0Z" fill="#174f4c"/><path d="M150 100q-30 14 6 28t-30 34h60q30-24 0-36t-12-26z" fill="#9fe0e0" opacity=".85"/>' + "".join(f'<path d="M{x} {y}l7-20 7 20z" fill="#0c3335"/>' for x, y in ((20, 122), (36, 126), (228, 116), (246, 120), (212, 122))))
    elif n == 7:                                     # science: planet and orbits
        a("".join(f'<circle cx="{rnd.uniform(0, w):.0f}" cy="{rnd.uniform(0, h):.0f}" r="{rnd.uniform(.4, 1.5):.1f}" fill="#fff"/>' for _ in range(60)))
        a('<g transform="translate(138 82) rotate(-18)"><ellipse rx="104" ry="30" fill="none" stroke="#9fd8ff" stroke-width="1.5"/><ellipse rx="78" ry="21" fill="none" stroke="#9fd8ff" stroke-width="5" opacity=".35"/><circle r="36" fill="#5a7fe0"/><path d="M-35 -8q35 14 70 0M-33 12q33 13 66 0" stroke="#a9c5ff" stroke-width="4" fill="none" opacity=".6"/><path d="M-78 0A78 21 0 0 0 78 0" fill="none" stroke="#9fd8ff" stroke-width="5" opacity=".7"/><circle cx="92" cy="-13" r="6" fill="#ffd79a"/></g>')
    elif n == 8:                                     # cooking: tagine and steam
        a('<path d="M84 122h108q-6 20-22 20h-64q-16 0-22-20z" fill="#e8a262"/><path d="M96 116q12-46 38-62 0-10 4-10t4 10q26 16 38 62z" fill="#c4552d"/>' + star(138, 94, 11, "#ffd79a") + rect(78, 114, 198, 123, "#ffd79a", 4) + "".join(f'<path d="M{x} 40q-8-10 0-18t0-16" stroke="#fff" stroke-width="3" opacity=".45" fill="none" stroke-linecap="round"/>' for x in (112, 138, 164)))
    else:                                            # travel: arches of a medina at sunset
        a('<circle cx="138" cy="92" r="34" fill="#ffe0a8"/>' + rect(0, 112, w, h, "#7a3d4c") + "".join(f'<path d="M{x} 162V{y}q{r}-{r * 1.3:.0f} {2 * r} 0V162Z" fill="#3b1f3d"/>' for x, y, r in ((14, 122, 18), (62, 128, 15), (182, 128, 15), (224, 122, 18))) + rect(112, 60, 128, 162, "#5a2d48") + rect(109, 56, 131, 62, "#8c4a58") + '<path d="M115 56q5-16 10 0z" fill="#ffd79a"/>')
    a('<path d="M0 0H168L88 162H0Z" fill="#fff" opacity=".05"/></g>')
    return "".join(o)


def visitor():
    return ('<g filter="url(#sh)"><path d="M12 128V82q0-26 34-28 34 2 34 28V128Z" fill="#2f7f8f"/><path d="M36 56l10 18 10-18z" fill="#eef1f5"/>'
            '<circle cx="46" cy="32" r="19" fill="#c98f68"/><path d="M26 32q-3-24 20-25 23 1 20 25-3-13-11-14-16 4-22-2-5 4-7 16z" fill="#2b1f1a"/>'
            '<circle cx="39" cy="33" r="1.9" fill="#241a16"/><circle cx="53" cy="33" r="1.9" fill="#241a16"/><path d="M40 41q6 5 12 0" stroke="#7d4a33" stroke-width="1.8" fill="none" stroke-linecap="round"/></g>'
            + rect(56, 88, 82, 112, "#c98a4b", 2) + '<path d="M69 88v24" stroke="#e9d3a6" stroke-width="3"/>')


def pleat(k):
    base = ["#c9b8a0", "#bba88f"][k]
    return ('<defs><linearGradient id="pl" x2="1"><stop stop-color="#6f5f50"/><stop offset=".3" stop-color="%s"/><stop offset=".52" stop-color="#f0e6d6"/><stop offset=".75" stop-color="%s"/><stop offset="1" stop-color="#5f5144"/></linearGradient></defs>'
            '<path d="M2 0H24V196q-5 5-11 1-6 4-11-1z" fill="url(#pl)"/><path d="M2 178H24V184H2Z" fill="#2d7f86" opacity=".75"/>' % (base, base))


def dot(color, r=8):
    return (f'<defs><radialGradient id="d"><stop stop-color="#fff"/><stop offset=".25" stop-color="{color}"/><stop offset=".5" stop-color="{color}" stop-opacity=".35"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient></defs><circle cx="{r}" cy="{r}" r="{r}" fill="url(#d)"/>')


CYAN, AMBER, GREEN, RED, VIOLET, TEXT = "#4fe0ea", "#ffb454", "#4fd6a0", "#ff6b74", "#a78bfa", "#dbe7f5"

UI_SPRITES = {}
for _k in range(24):
    UI_SPRITES[f"robot_{_k}"] = (36, 36, f'<g transform="rotate({_k * 15} 18 18)">{robot(36)}</g>')
for _k in range(6):
    UI_SPRITES[f"fan_{_k}"] = (122, 122, fan(122, _k * 360 / 7 / 6))
    UI_SPRITES[f"fridgedoor_{_k}"] = (W, HGT, fridge_door(_k))
for _k in range(24):
    UI_SPRITES[f"drum_{_k}"] = (122, 122, drum(122, _k * 15))
for _k in range(12):
    UI_SPRITES[f"spin_{_k}"] = (122, 122, drum(122, _k * 30, True))
for _k in range(1, 10):
    UI_SPRITES[f"screen_{_k}"] = (276, 162, screen(_k))
UI_SPRITES["screen_camera"] = (276, 162, f'<g transform="scale(1.0147)">{porch()}</g><g transform="translate(92 34)">{visitor()}</g>')
UI_SPRITES.update({
    "grille": (122, 122, grille(122)), "glass": (122, 122, glass(122)), "visitor": (92, 130, visitor()),
    "pleat_0": (26, 202, pleat(0)), "pleat_1": (26, 202, pleat(1)),
    "rod": (330, 14, '<g filter="url(#sh2)">' + rect(8, 4, 322, 9, "url(#metal)", 3) + star(8, 6.5, 6, "#d9b06a") + star(322, 6.5, 6, "#d9b06a") + "</g>"),
    "dot_cyan": (16, 16, dot(CYAN)), "dot_amber": (16, 16, dot(AMBER)), "dot_dust": (12, 12, dot("#d9a78a", 6)),
    "drop": (8, 8, dot("#9fe4ff", 4)),
})


def mark(size, plate=False):
    """The DAR logo (drawn in art_logo.py), small."""
    from smart_ui.bake import art_logo as L
    view = "0 0 1024 1024" if plate else "78 78 868 868"
    return L.svg(L.icon(size) if plate else L.symbol(400, 74 if size < 48 else 60, size >= 30, 1.08), size, size, view)


for _k in range(7):                # the bolt slides out of the door edge
    UI_SPRITES[f"bolt_{_k}"] = (42, 30, rect(0, 3, 3 + _k * 5.2, 25, "url(#metal)", 2) + f'<path d="M0 8H{1 + _k * 5.2}" stroke="#fff" stroke-opacity=".6"/>')
# the back of the sofa, in front of the TV: the people sit behind it
UI_SPRITES["sofa_back"] = (330, 40, '<g filter="url(#sh)">' + rect(6, 8, 324, 60, "#2c3f59", 12) + rect(6, 8, 324, 16, "#48617f", 6)
                           + '<path d="M112 16V44M218 16V44" stroke="#1d2c42" stroke-width="1.6"/></g>')
UI_SPRITES["visitor_night"] = (92, 130, '<filter id="nv"><feColorMatrix values=".08 .16 .04 0 0  .32 .62 .13 0 .06  .12 .25 .06 0 0  0 0 0 1 0"/></filter><g filter="url(#nv)">' + visitor() + "</g>")

# --------------------------------------------------------------- line icons
ICONS = {     # 24 x 24, drawn with one pen
    "AC": "M3 5h18v7H3zM6 9h12M7 16q-2 2 0 4M12 16q-2 2 0 4M17 16q-2 2 0 4",
    "LIGHT": "M12 3a6 6 0 0 0-3.5 10.900V16h7v-2.100A6 6 0 0 0 12 3zM9.5 19h5M10.5 21.500h3",
    "PURIFIER": "M6 3h12v18H6zM12 13.500a3.7 3.7 0 1 0 0-7.4 3.7 3.7 0 0 0 0 7.400zM9 17.500h6M12 9.800h.01",
    "VACUUM": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 14a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM6 6.500q6-3.5 12 0",
    "WASHER": "M4 3h16v18H4zM4 7.500h16M12 18.500a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9zM8 5.200h.01M8.5 14.500q1.8-1.5 3.5 0t3.5 0",
    "LOCK": "M5 11h14v10H5zM8 11V7.500a4 4 0 0 1 8 0V11M12 15v2.5",
    "TV": "M2.5 5h19v12h-19zM8 20.500h8M12 17v3.5",
    "CURTAIN": "M3 3.500h18M5 3.500q1.5 9-1 17M19 3.500q-1.5 9 1 17M9 3.500q.5 9-1.5 17h-3.500M15 3.500q-.5 9 1.5 17h3.5",
    "FRIDGE": "M6 2.500h12v19H6zM6 9.500h12M9 5.500v1.500M9 12.500v3.5",
    "DOORBELL": "M12 4a5.5 5.5 0 0 0-5.5 5.500V14L5 17h14l-1.5-3V9.500A5.5 5.5 0 0 0 12 4zM10 20a2 2 0 0 0 4 0M12 4V2.5",
    "SPRINKLER": "M12 21v-7M9 14h6M12 11q-1-6-7-6M12 11q1-6 7-6M12 11V4M4 9h.01M20 9h.01M8 8.500h.01M16 8.500h.01",
    "device": "M5 5h14v14H5zM9 9h6v6H9z",
    # scenarios
    "HOME": "M3.5 11.500L12 4l8.5 7.500M6 10v10h12V10M10 20v-5.500h4V20", "LEAVE_HOME": "M13 4H5v16h8M10 12h11M17.5 8.500L21 12l-3.5 3.5",
    "MOVIE": "M3 6h18v12H3zM7 6v12M17 6v12M3 10h4M3 14h4M17 10h4M17 14h4", "GOOD_NIGHT": "M20 14.500A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.500z",
    "MORNING": "M4 18h16M7 18a5 5 0 0 1 10 0M12 9V5.500M5.5 11.500L4 10M18.5 11.500L20 10", "CLEANING": "M14 3l-3.5 9M7 12h8l1.5 9h-11zM9 21l.500-4M13 21v-4",
    "STUDY": "M3 5.500q5-1.5 9 1.5 4-3 9-1.500V19q-5-1.5-9 1.5-4-3-9-1.500zM12 7v13.5", "PARTY": "M4 20.500L8.5 8l7.5 7.500zM14 9q3-1 2.5-5M16 12q3-2 5-1M12.5 5h.01M19.5 7h.01",
    "VACATION": "M12 21q1-8-1-12M11 9q-4-4-8-1M11 9Q9 4 5 3.500M11 9q1-5 6-5M11 9q5-2 8 2M6 21h12", "EMERGENCY": "M12 3.500L21.5 20h-19zM12 10v4.500M12 17.300h.01",
    # navigation and states
    "control": "M4 7h9M17 7h3M4 17h3M11 17h9M15 4.500v5M9 14.500v5", "scenarios": "M6 4l13 8-13 8z", "rules": "M5 5h5v5H5zM14 14h5v5h-5zM10 7.500h4q2.5 0 2.5 2.500v4",
    "activity": "M3 12h4l2.5-7 4.5 14 2.5-7H21", "ok": "M4.5 12.500l5 5 10-11", "bad": "M6 6l12 12M18 6L6 18", "offline": "M4 4l16 16M8.5 15.500a5 5 0 0 1 5-1.500M5 12a10 10 0 0 1 4-2.500M12 19h.01M19 12a10 10 0 0 0-5-2.7",
    "wait": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3.5 2", "power": "M12 3.500v8M7 6.500a7.5 7.5 0 1 0 10 0",
    "link": "M12 19h.01M8.5 15.500a5 5 0 0 1 7 0M5 12a10 10 0 0 1 14 0M2 8.500a15 15 0 0 1 20 0", "arrow": "M5 12h14M13 6l6 6-6 6", "expand": "M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7",
}
ICON_COLORS = {"on": CYAN, "text": TEXT, "dim": "#7f94b3", "off": "#465873", "amber": AMBER, "good": GREEN, "bad": RED, "violet": VIOLET, "dark": "#07121f"}


def icon(name, size, color):
    return (f'<g transform="scale({size / 24})" fill="none" stroke="{color}" stroke-width="{1.7 if size > 18 else 2.1}" stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></g>')


def _app_icon(device):
    from smart_ui.bake import art_logo as L
    return L.svg(L.device_icon(device), 48, 48, "0 0 1024 1024")


# the logo, and the icons of the windows in the taskbar
UI_SPRITES["logo"] = (38, 38, mark(38))
UI_SPRITES["app_DAR"] = (48, 48, mark(48, plate=True))
for _d in ("LOCK", "AC", "VACUUM", "WASHER", "LIGHT", "PURIFIER", "TV", "FRIDGE", "SPRINKLER", "CURTAIN", "DOORBELL"):
    UI_SPRITES["app_" + _d] = (48, 48, _app_icon(_d))


DEVICE_IDS = ("AC", "LIGHT", "PURIFIER", "VACUUM", "WASHER", "LOCK", "TV", "CURTAIN", "FRIDGE", "DOORBELL", "SPRINKLER", "device")
SCENARIO_IDS = ("HOME", "LEAVE_HOME", "MOVIE", "GOOD_NIGHT", "MORNING", "CLEANING", "STUDY", "PARTY", "VACATION", "EMERGENCY")


def _icons(names, size, colors):
    for n in names:
        for c in colors:
            UI_SPRITES[f"i{size}_{n}_{c}"] = (size, size, icon(n, size, ICON_COLORS[c]))


_icons(DEVICE_IDS, 24, ("on", "dim", "off"))
_icons(DEVICE_IDS, 36, ("on", "off"))
_icons(SCENARIO_IDS, 24, ("on", "dim", "violet"))
_icons(("control", "scenarios", "rules", "activity"), 18, ("on", "dim"))
_icons(("ok", "bad", "offline", "wait", "power", "link", "arrow", "expand"), 14, tuple(ICON_COLORS))

# ------------------------------------------- small parts on the floor plan --

MINI = {}
for _k in range(24):
    MINI[f"robot_{_k}"] = (30, 30, f'<g transform="rotate({_k * 15} 15 15)">{robot(30)}</g>')
for _k in range(6):
    MINI[f"purifier_{_k}"] = (42, 42, '<g filter="url(#sh2)">' + rect(3, 3, 39, 39, "url(#body)", 11) + f'<circle cx="21" cy="21" r="14.5" fill="#141f34"/></g><g transform="translate(7.5 7.5)">{fan(27, _k * 360 / 7 / 6)}</g>')
for _k in range(24):
    MINI[f"drum_{_k}"] = (28, 28, f'<g transform="scale({28 / 122})">{drum(122, _k * 15)}</g>')
for _k in range(8):
    _a = -34 * _k / 7
    MINI[f"door_{_k}"] = (72, 72, f'<g transform="rotate({_a} 8 60)"><g filter="url(#sh2)">' + rect(8, 57, 64, 63, "#b98a5a", 1.5) + '<path d="M9 58.500H63" stroke="#e8c79a" stroke-width="1"/><circle cx="58" cy="60" r="2.2" fill="#f0d79a"/></g></g>')
MINI.update({
    "ac": (112, 20, '<g filter="url(#sh2)">' + rect(4, 2, 108, 15, "url(#white)", 4) + rect(10, 11, 102, 14, "#25344f", 1.5) + "</g>"),
    "tv": (104, 16, '<g filter="url(#sh2)">' + rect(4, 4, 100, 10, "#0a101c", 2) + '<path d="M6 4.500H98" stroke="#6d86ab" stroke-width="1"/></g>'),
    "fridge_door": (60, 24, '<g filter="url(#sh2)">' + rect(4, 4, 12, 20, "url(#metal)", 2) + "</g>"),
    "fridge_open": (56, 56, '<g transform="rotate(62 6 6)"><g filter="url(#sh2)">' + rect(6, 3, 50, 9, "url(#white)", 2) + "</g></g>"),
    "fridge_glow": (100, 78, '<path d="M26 4H70L96 74H22Z" fill="url(#beam)" filter="url(#soft2)"/>'),
    "pleat": (12, 14, '<g filter="url(#sh2)"><ellipse cx="6" cy="7" rx="4" ry="4.6" fill="#d8c8b0"/><ellipse cx="5" cy="6" rx="1.8" ry="2.6" fill="#f5ecdf"/></g>'),
    "sprinkler": (26, 26, '<g filter="url(#sh2)"><circle cx="13" cy="13" r="9" fill="url(#dark)" stroke="#8fa9cc" stroke-width="1"/><circle cx="13" cy="13" r="4" fill="url(#metal)"/></g>'),
    "doorbell": (22, 26, '<g filter="url(#sh2)">' + rect(5, 3, 17, 22, "#22304a", 5, 'stroke="#9fb8da" stroke-width="1"') + '<circle cx="11" cy="9" r="2.4" fill="#7fb4e8"/><circle cx="11" cy="17" r="2.8" fill="#dbe7f5"/></g>'),
    "lamp_on": (44, 44, '<circle cx="22" cy="22" r="22" fill="url(#halo)"/><circle cx="22" cy="22" r="6.5" fill="#fff"/>'),
    "lamp_off": (20, 20, '<g filter="url(#sh2)"><circle cx="10" cy="10" r="6.5" fill="#2b3a57" stroke="#7f98bd" stroke-width="1"/><circle cx="10" cy="10" r="2" fill="#7f98bd"/></g>'),
    "hub": (40, 40, '<circle cx="20" cy="20" r="19" fill="url(#halo)" opacity=".22"/><g filter="url(#sh2)"><g transform="translate(7 7)">' + mark(26) + "</g></g>"),
    "drop": (8, 8, dot("#a9e8ff", 4)), "dot_cyan": (14, 14, dot(CYAN, 7)), "dot_amber": (14, 14, dot(AMBER, 7)),
    "msg_cmd": (26, 26, dot(CYAN, 13)), "msg_ok": (26, 26, dot(GREEN, 13)), "msg_bad": (26, 26, dot(RED, 13)), "msg_event": (26, 26, dot(AMBER, 13)),
})


# ===================================================================== maps

def arc_map(w, h, cx, cy, r, thick, start, sweep):
    """A ring gauge that fills clockwise. Returns f(x, y) -> (when, alpha)."""
    import numpy as np

    def f(x, y):
        dx, dy = x - cx, y - cy
        dist = np.sqrt(dx * dx + dy * dy)
        ang = (np.degrees(np.arctan2(dy, dx)) - start) % 360
        when = np.where(ang <= sweep, ang / sweep, np.where(ang < sweep + (360 - sweep) / 2, 1, 0))
        end = np.radians(np.where(when >= 1, start + sweep, start))
        capd = np.sqrt((dx - r * np.cos(end)) ** 2 + (dy - r * np.sin(end)) ** 2)
        d = np.where(ang <= sweep, np.abs(dist - r), capd) - thick / 2
        return when, -d
    return w, h, f


def trail_map(w, h, route, width):
    """The path of the robot: each floor point knows WHEN the robot passes."""
    import numpy as np

    def f(x, y):
        lengths = [math.dist(a, b) for a, b in zip(route, route[1:])]
        total, done = sum(lengths), 0
        best_d, when = np.full(x.shape, 1e9), np.zeros(x.shape)
        for (a, b), n in zip(zip(route, route[1:]), lengths):
            ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
            t = np.clip((x - a[0]) * ux + (y - a[1]) * uy, 0, n)
            d = np.sqrt((x - a[0] - ux * t) ** 2 + (y - a[1] - uy * t) ** 2)
            first = (best_d > width / 2) & (d < best_d)        # the FIRST passage counts
            when = np.where(first, (done + t) / total, when)
            best_d = np.minimum(best_d, d)
            done += n
        return when, width / 2 - best_d
    return w, h, f


def water_map(size):
    import numpy as np
    c = size / 2

    def f(x, y):
        return np.clip((size - y) / size, 0, 1), c - 1 - np.sqrt((x - c) ** 2 + (y - c) ** 2)
    return size, size, f


UI_MAPS = {
    "vac_trail": trail_map(W, VAC_H, [((x - 264) * ROOM_ZOOM, (y - 30) * ROOM_ZOOM) for x, y in H.VACUUM_ROUTE], 23 * ROOM_ZOOM), "water": water_map(122),
    "gauge": arc_map(150, 150, 75, 75, 64, 9, 135, 270), "gauge_small": arc_map(76, 76, 38, 38, 32, 6, 135, 270),
}
MINI_MAPS = {"trail": trail_map(900, 560, H.VACUUM_ROUTE, 23)}
