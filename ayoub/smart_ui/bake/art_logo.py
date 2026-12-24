"""art_logo.py - the DAR logo. Two woven squares make the 8-point star of
Moroccan tiles; inside, the lit door of a house ("dar" means home).

    python -m smart_ui.bake.art_logo      (in ayoub/, needs Chromium + Pillow)

writes smart_ui/logo/: one .ico per device program, dar_logo.svg/.png (symbol), dar_icon.png and dar.ico
(app icon with a background), dar_wordmark.svg/.png (symbol + name).
"""

import json
import math
import os
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "logo")
DEVICES = ("LOCK", "AC", "VACUUM", "WASHER", "LIGHT", "PURIFIER", "TV", "FRIDGE", "SPRINKLER", "CURTAIN", "DOORBELL")

DEFS = '''<defs>
<linearGradient id="la" gradientUnits="userSpaceOnUse" x1="140" y1="100" x2="880" y2="920"><stop offset="0" stop-color="#8ff4f5"/><stop offset=".5" stop-color="#38d3de"/><stop offset="1" stop-color="#1590a6"/></linearGradient>
<linearGradient id="lb" gradientUnits="userSpaceOnUse" x1="880" y1="120" x2="140" y2="900"><stop offset="0" stop-color="#cdbcff"/><stop offset=".5" stop-color="#9a80f2"/><stop offset="1" stop-color="#5b48bd"/></linearGradient>
<linearGradient id="ld" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff9f45"/><stop offset=".55" stop-color="#ffc46b"/><stop offset="1" stop-color="#fff0c4"/></linearGradient>
<radialGradient id="lg"><stop offset="0" stop-color="#ffb65c" stop-opacity=".55"/><stop offset=".5" stop-color="#ff9f45" stop-opacity=".16"/><stop offset="1" stop-color="#ff9f45" stop-opacity="0"/></radialGradient>
<linearGradient id="lf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffcf83" stop-opacity=".6"/><stop offset="1" stop-color="#ffb65c" stop-opacity="0"/></linearGradient>
<linearGradient id="lt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#223d66"/><stop offset="1" stop-color="#0a1226"/></linearGradient>
<radialGradient id="lh" cx=".32" cy=".12" r=".9"><stop offset="0" stop-color="#5fd6e8" stop-opacity=".30"/><stop offset="1" stop-color="#5fd6e8" stop-opacity="0"/></radialGradient>
</defs>'''


def corners(turn, r):
    return [(512 + r * math.cos(math.radians(turn + 90 * i)), 512 + r * math.sin(math.radians(turn + 90 * i))) for i in range(4)]


def path(points, closed=True):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + ("Z" if closed else "")


def door(k=1.0, cy=530):
    """A horseshoe arch, k = size."""
    def p(x, y):
        return f"{512 + x * k:.1f} {cy + y * k:.1f}"
    return (f"M{p(-86, 150)}V{cy + 16 * k:.1f}C{p(-122, -22)} {p(-112, -112)} {p(0, -178)}"
            f"C{p(112, -112)} {p(122, -22)} {p(86, 16)}V{cy + 150 * k:.1f}Z")


def symbol(size=400, thick=54, weave=True, door_size=1.0, gap="#0c1730", fill="#0f1d38"):
    """The star and the door, in a 1024 x 1024 square."""
    a, b = corners(45, size), corners(0, size)
    o = [f'<path d="{path(a)}" fill="{fill}"/><path d="{path(b)}" fill="{fill}"/>',
         '<circle cx="512" cy="560" r="290" fill="url(#lg)"/>']

    def band(d, color):
        cut = f'<path d="{d}" fill="none" stroke="{gap}" stroke-width="{thick + 26}" stroke-linejoin="round"/>' if weave else ""
        return cut + f'<path d="{d}" fill="none" stroke="url(#{color})" stroke-width="{thick}" stroke-linejoin="round"/>'

    o.append(band(path(a), "la") + band(path(b), "lb"))
    if weave:                        # at every second crossing the first square passes over the second
        for i in range(4):
            over, under = path([a[i], a[(i + 1) % 4]], False), path([b[(i + 1) % 4], b[(i + 2) % 4]], False)
            for name, width in (("in", thick), ("out", thick + 28)):
                o.append(f'<mask id="{name}{i}" maskUnits="userSpaceOnUse" x="0" y="0" width="1024" height="1024"><path d="{under}" stroke="#fff" stroke-width="{width}"/></mask>')
            o.append(f'<g mask="url(#in{i})"><path d="{over}" stroke="{gap}" stroke-width="{thick + 26}"/></g>'
                     f'<g mask="url(#out{i})"><path d="{over}" stroke="url(#la)" stroke-width="{thick}"/></g>')
        y = 530 + 150 * door_size
        o.append(f'<path d="M{512 - 86 * door_size} {y}H{512 + 86 * door_size}L{512 + 134 * door_size} {y + 74}H{512 - 134 * door_size}Z" fill="url(#lf)"/>')   # light on the floor
    o.append(f'<path d="{door(door_size)}" fill="url(#ld)"/>')
    return "".join(o)


def plate(content):
    """The app icon: the symbol on a rounded midnight-blue plate."""
    return ('<rect x="24" y="24" width="976" height="976" rx="226" fill="url(#lt)"/><rect x="24" y="24" width="976" height="976" rx="226" fill="url(#lh)"/>'
            '<rect x="29" y="29" width="966" height="966" rx="221" fill="none" stroke="#6fb9d6" stroke-opacity=".35" stroke-width="8"/>' + content)


def icon(pixels):
    """Small icons need fewer and thicker lines."""
    if pixels <= 24:
        return plate(symbol(410, 84, False, 1.12))
    if pixels <= 48:
        return plate(symbol(405, 68, False, 1.08))
    return plate(symbol(372, 52, door_size=.94))


def device_icon(device, color="#5fe3ec"):
    """The icon of one device program: its drawing on the same plate."""
    from smart_ui.bake.art_devices import ICONS
    return plate(f'<circle cx="512" cy="512" r="420" fill="url(#lg)" opacity=".5"/><g transform="translate(200 200) scale(26)" fill="none" stroke="{color}" '
                 f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[device]}"/></g>')


def svg(content, w=1024, h=1024, view=None):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{view or f"0 0 {w} {h}"}">{DEFS}{content}</svg>'


def wordmark():
    """Symbol + the name, drawn as lines. The A is the arch of the door."""
    line = 'fill="none" stroke="#eef5ff" stroke-width="62" stroke-linejoin="round" stroke-linecap="round"'
    d = '<path d="M0 0V400H110A200 200 0 0 0 110 0Z" %s/>' % line
    a = '<path d="M0 400V190Q0 60 150 -8Q300 60 300 190V400" %s/><circle cx="150" cy="272" r="40" fill="#ffc46b"/>' % line
    r = '<path d="M0 400V0H140A120 120 0 0 1 140 240H0M140 240L270 400" %s/>' % line
    text = "".join(f'<g transform="translate({x} 312)">{g}</g>' for x, g in ((1120, d), (1560, a), (1990, r)))
    return svg(symbol() + text, 2400, 1024)


def render(jobs):
    with tempfile.TemporaryDirectory() as tmp:
        todo = []
        for i, (picture, png, w, h) in enumerate(jobs):
            name = os.path.join(tmp, f"{i}.svg")
            with open(name, "w", encoding="utf-8") as f:
                f.write(picture.replace("<svg ", f'<svg style="width:{w}px;height:{h}px" ', 1))
            todo.append({"svg": name, "png": png, "width": w, "height": h, "scale": 1})
        with open(os.path.join(tmp, "jobs.json"), "w") as f:
            json.dump(todo, f)
        subprocess.run(["node", os.path.join(HERE, "render.js"), os.path.join(tmp, "jobs.json")], check=True)


def main():
    from PIL import Image
    os.makedirs(OUT, exist_ok=True)

    def out(name):
        return os.path.join(OUT, name)

    for name, picture in (("dar_logo.svg", svg(symbol())), ("dar_wordmark.svg", wordmark())):
        with open(out(name), "w", encoding="utf-8") as f:
            f.write(picture)
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    icons = {"dar": icon, **{d.lower(): (lambda _size, d=d: device_icon(d)) for d in DEVICES}}
    with tempfile.TemporaryDirectory() as tmp:
        def small(name, size):
            return os.path.join(tmp, f"{name}{size}.png")
        render([(svg(symbol()), out("dar_logo.png"), 1024, 1024), (svg(icon(1024)), out("dar_icon.png"), 1024, 1024),
                (wordmark(), out("dar_wordmark.png"), 1600, 683)]
               + [(svg(draw(s)), small(name, s), s, s) for name, draw in icons.items() for s in sizes])
        for name in icons:
            images = [Image.open(small(name, s)).convert("RGBA") for s in sizes]
            images[-1].save(out(name + ".ico"), sizes=[(s, s) for s in sizes], append_images=images[:-1])


if __name__ == "__main__":
    main()
