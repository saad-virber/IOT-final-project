"""art_people.py - our drawing of the people (only for bake.py).

Every picture is drawn once and dressed later: the file does not hold colors but
MATERIALS (skin, hair, top, legs, prop) and how light each pixel is. While the
program runs, images.py/people_view.py puts the clothes of a person and the light
of the room in the palette. So 3 drawings are enough for ten people.
"""

import io
import json
import zipfile

import numpy as np
from PIL import Image

from smart_ui.people import FRONT, MATERIALS, SHADES, STYLES, TOP

IDS = {"shadow": "#ff0000", "skin": "#00ff00", "hair": "#0000ff", "top": "#ffff00", "legs": "#ff00ff", "prop": "#00ffff"}


class Pen:
    """Gives every shape its color: a gray (mode 'gray') or its material (mode 'id')."""

    def __init__(self, mode):
        self.mode = mode

    def __call__(self, material, light=.62):
        if self.mode == "id":
            return IDS[material]
        v = round(255 * light)
        return f"rgb({v},{v},{v})"

    def blur(self):
        return "" if self.mode == "id" else 'filter="url(#b)"'


# ------------------------------------------------- seen from above, facing right

def from_above(c, style, pose):
    a = []
    foot = {"walk1": 5.5, "walk2": -5.5}.get(pose, 0)
    sitting = pose in ("sit", "read")
    a.append(f'<ellipse cx="1" cy="2.5" rx="{12 if sitting else 9}" ry="12.5" fill="{c("shadow", 0)}" opacity="{1 if c.mode == "id" else .5}" {c.blur()}/>')
    if sitting:                                             # thighs and shoes, forward
        for y in (-4.6, 4.6):
            a.append(f'<rect x="1" y="{y - 3.1}" width="15" height="6.2" rx="3" fill="{c("legs", .6)}"/><ellipse cx="17" cy="{y}" rx="3.2" ry="2.5" fill="{c("prop", .3)}"/>')
    elif pose not in ("dance1", "dance2"):
        for y, x in ((-4, foot), (4, -foot)):
            a.append(f'<ellipse cx="{x + 2}" cy="{y}" rx="5.2" ry="2.9" fill="{c("legs", .45)}"/><ellipse cx="{x + 5}" cy="{y}" rx="2.8" ry="2.3" fill="{c("prop", .3)}"/>')
    else:
        d = 3 if pose == "dance1" else -3
        for y, x in ((-6, d), (6, -d)):
            a.append(f'<ellipse cx="{x + 2}" cy="{y}" rx="5" ry="2.9" fill="{c("legs", .45)}"/><ellipse cx="{x + 5}" cy="{y}" rx="2.8" ry="2.3" fill="{c("prop", .3)}"/>')
    # arms: (hand x, hand y) for the left (-) and right (+) side
    hands = {"stand": ((3, -11), (3, 11)), "walk1": ((-5, -10.5), (7, 10.5)), "walk2": ((7, -10.5), (-5, 10.5)),
             "dance1": ((10, -14), (-3, 16)), "dance2": ((-3, -16), (10, 14)), "use": ((13, -5), (13, 5)),
             "sit": ((8, -7.5), (8, 7.5)), "read": ((11, -4), (11, 4)), "drink": ((3, -11), (11, 6))}[pose]
    for (x, y), side in zip(hands, (-1, 1)):
        a.append(f'<path d="M0 {side * 8.2}Q{x * .4:.1f} {(y + side * 11) / 2:.1f} {x} {y}" stroke="{c("top", .5)}" stroke-width="5" stroke-linecap="round" fill="none"/>'
                 f'<circle cx="{x}" cy="{y}" r="2.3" fill="{c("skin", .7)}"/>')
    a.append(f'<ellipse cx="-.5" cy="0" rx="5.8" ry="10.3" fill="{c("top", .52)}"/><ellipse cx="-1.4" cy="-1.5" rx="3.6" ry="7.6" fill="{c("top", .68)}"/>')
    if pose == "read":
        a.append(f'<rect x="9.5" y="-5" width="7" height="10" rx=".8" fill="{c("prop", .95)}"/><path d="M13 -5v10" stroke="{c("prop", .6)}" stroke-width=".8"/>')
    if pose == "drink":
        a.append(f'<circle cx="13" cy="6" r="2.6" fill="{c("prop", .95)}"/><circle cx="13" cy="6" r="1.5" fill="{c("prop", .5)}"/>')
    # the head: skin in front, hair (or a scarf) behind
    if style == "long":
        a.append(f'<ellipse cx="-3.5" cy="0" rx="5.4" ry="6.6" fill="{c("hair", .45)}"/>')
    if style == "scarf":
        a.append(f'<ellipse cx="-2" cy="0" rx="7" ry="7.8" fill="{c("hair", .5)}"/>')
    a.append(f'<circle cx="1.4" cy="0" r="6" fill="{c("skin", .7)}"/><ellipse cx="7.3" cy="0" rx="1.3" ry="1.1" fill="{c("skin", .62)}"/>')
    a.append(f'<path d="M4.6 -5.3A6.6 6.6 0 1 0 4.6 5.3Q2.6 0 4.6 -5.3Z" fill="{c("hair", .55)}"/><ellipse cx="-1.2" cy="-1.8" rx="3" ry="2.4" fill="{c("hair", .72)}"/>')
    return "".join(a)


def asleep(c, style):
    """In bed, the head up. The blanket goes over the body ('legs' = blanket)."""
    return (f'<path d="M-15 17Q-17 60-13 96H13Q17 60 15 17Q0 8-15 17Z" fill="{c("legs", .55)}"/><path d="M-9 22Q-11 60-8 92H2Q4 55 3 19Z" fill="{c("legs", .68)}"/>'
            f'<path d="M-15 17Q0 8 15 17L15 25Q0 16-15 25Z" fill="{c("legs", .9)}"/>'
            f'<ellipse cx="0" cy="1.500" rx="8" ry="8.6" fill="{c("shadow", 0)}" opacity="{1 if c.mode == "id" else .3}" {c.blur()}/>'
            f'<circle cy="1" r="6.6" fill="{c("skin", .7)}"/><path d="M-7 2A7 7 0 0 1 7 2Q4 -3 0 -2.500Q-4 -3 -7 2Z" fill="{c("hair", .55)}"/>'
            f'<path d="M-3.800 3q1.200 1 2.400 0M1.400 3q1.200 1 2.400 0" stroke="{c("hair", .3)}" stroke-width=".9" fill="none"/>')


# ----------------------------------------------- seen from the front (48 x 78 units)

def from_front(c, style, pose):
    back, a = pose.startswith("back"), []
    if pose == "asleep":                                    # the head on the pillow, the rest under the blanket
        return (f'<path d="M4 74Q6 57 24 56T44 74Z" fill="{c("legs", .7)}"/><ellipse cx="24" cy="49" rx="7.6" ry="7.4" fill="{c("skin", .7)}"/>'
                f'<path d="M16 48Q15 39.500 24 39.500T32 48Q28 44 24 44.500Q20 44 16 48Z" fill="{c("hair", .55)}"/>'
                f'<path d="M19.500 50q1.500 1.200 3 0M25.500 50q1.500 1.200 3 0" stroke="{c("hair", .3)}" stroke-width="1" fill="none"/>')
    step = {"walk1": 1, "walk2": -1, "back_walk1": 1, "back_walk2": -1, "dance1": 1.3, "dance2": -1.3}.get(pose, 0)
    sitting = pose in ("sit", "read")
    a.append(f'<ellipse cx="24" cy="74" rx="13" ry="2.800" fill="{c("shadow", 0)}" opacity="{1 if c.mode == "id" else .45}" {c.blur()}/>')
    drop = 12 if sitting else 0
    a.append(f'<g transform="translate({1.5 * step} {drop})">')
    if style != "short" and not back:                       # long hair or a scarf behind the shoulders
        a.append(f'<path d="M15 12Q15 1 24 1T33 12L34 {25 if style == "long" else 23}Q24 29 14 {25 if style == "long" else 23}Z" fill="{c("hair", .42)}"/>')
    if sitting:
        for x in (18.5, 29.5):
            a.append(f'<path d="M{x} 44V60" stroke="{c("legs", .45)}" stroke-width="7" stroke-linecap="round"/><ellipse cx="{x}" cy="47" rx="4.600" ry="4" fill="{c("legs", .68)}"/><ellipse cx="{x}" cy="61.500" rx="4.300" ry="2.200" fill="{c("prop", .3)}"/>')
    else:
        for x, s in ((20, step), (28, -step)):
            lift = max(0, s) * 3.2
            a.append(f'<path d="M{x} 42L{x - s * .8:.1f} {56 - lift * .5:.1f}L{x - 1.5 * step + s * 1.2:.1f} {70 - lift:.1f}" stroke="{c("legs", .6 if s >= 0 else .5)}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
                     f'<ellipse cx="{x - 1.5 * step + s * 1.2:.1f}" cy="{72.500 - lift:.1f}" rx="4.400" ry="2.300" fill="{c("prop", .3)}"/>')
    arms = {"dance1": ((9, 34, 5, 10), (39, 34, 45, 30)), "dance2": ((9, 34, 3, 30), (39, 34, 43, 10)), "use": ((12, 34, 19, 33), (36, 34, 29, 33)),
            "sit": ((12, 36, 18, 44), (36, 36, 30, 44)), "read": ((12, 36, 20, 37), (36, 36, 28, 37)), "drink": ((11, 34, 11.500, 45), (38, 34, 33, 25)),
            "wave": ((11, 34, 11.500, 45), (41, 24, 43, 9))}.get(pose, ((11.500, 34, 11 + 2 * step, 45), (36.500, 34, 37 + 2 * step, 45)))
    for (ex, ey, hx, hy), sx in zip(arms, (15, 33)):
        a.append(f'<path d="M{sx} 24L{ex} {ey}L{hx} {hy}" stroke="{c("top", .5)}" stroke-width="5.400" stroke-linecap="round" stroke-linejoin="round" fill="none"/><circle cx="{hx}" cy="{hy}" r="2.900" fill="{c("skin", .7)}"/>')
    robe = 50 if style == "scarf" and not sitting else 45
    a.append(f'<path d="M14 25Q14 20 20 20H28Q34 20 34 25L33 {robe}Q24 {robe + 2} 15 {robe}Z" fill="{c("top", .6)}"/><path d="M14 25Q14 20 20 20H22L19 {robe}Q16 {robe} 15 {robe}Z" fill="{c("top", .72)}"/>')
    a.append(f'<path d="M21 17h6v4q-3 3-6 0z" fill="{c("skin", .55)}"/>')
    if back:
        a.append(f'<circle cx="24" cy="10.500" r="8.300" fill="{c("hair", .55)}"/><ellipse cx="21.500" cy="7.500" rx="4" ry="3" fill="{c("hair", .7)}"/>')
        if style != "short":
            a.append(f'<path d="M15.700 10H32.300L33.500 {27 if style == "long" else 25}Q24 30 14.500 {27 if style == "long" else 25}Z" fill="{c("hair", .5)}"/><path d="M18 10h5l-1 17q-4 0-6-1z" fill="{c("hair", .62)}"/>')
    else:
        a.append(f'<ellipse cx="24" cy="11" rx="7.400" ry="8.200" fill="{c("skin", .7)}"/>')
        if style == "scarf":
            a.append(f'<path d="M14.500 13Q14 1.500 24 1.500T33.500 13Q33 22 24 25Q15 22 14.500 13ZM24 5Q18 5.500 18 12T24 19.500T30 12T24 5Z" fill-rule="evenodd" fill="{c("hair", .62)}"/>')
        else:
            a.append(f'<path d="M16 12Q14.500 1 24.500 1.500T32 12Q31 7 28 6.500Q22 8 19 6Q17 8 16 12Z" fill="{c("hair", .55)}"/>')
        a.append(f'<circle cx="21.200" cy="11.500" r="1" fill="{c("shadow", 0)}"/><circle cx="26.800" cy="11.500" r="1" fill="{c("shadow", 0)}"/><path d="M21.500 15q2.500 2 5 0" stroke="{c("skin", .3)}" stroke-width="1" fill="none" stroke-linecap="round"/>')
    if pose == "drink":
        a.append(f'<path d="M30.500 17h5.500l-.8 7h-3.900z" fill="{c("prop", .95)}"/>')
    if pose == "read":
        a.append(f'<path d="M17 31l7 2 7-2v10l-7 2-7-2z" fill="{c("prop", .92)}"/><path d="M24 33v10" stroke="{c("prop", .55)}" stroke-width=".8"/>')
    return "".join(a) + "</g>"


# ---------------------------------------------------------------- the file

def sheet(kind, style, mode, cells):
    """All the pictures of one style on one sheet, for one browser render."""
    c, cw, ch = Pen(mode), *cells
    out, col = [], 0
    crisp = ' shape-rendering="crispEdges"' if mode == "id" else ""
    names = names_of(kind)
    w, h = cw * 16, ch * (-(-len(names) // 16))
    for i, (name, pose, turn) in enumerate(names):
        x, y = i % 16 * cw, i // 16 * ch
        if kind == "top":
            body = f'<g transform="translate({cw / 2} {ch / 2}) rotate({turn})">{from_above(c, style, pose)}</g>'
        elif kind == "bed":
            body = f'<g transform="translate({cw / 2} 14)">{asleep(c, style)}</g>'
        else:
            body = from_front(c, style, pose)
        out.append(f'<svg x="{x}" y="{y}" width="{cw}" height="{ch}">{body}</svg>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"{crisp}><defs><filter id="b" x="-60%" y="-60%" width="220%" height="220%">'
            f'<feGaussianBlur stdDeviation="1.6"/></filter></defs>{"".join(out)}</svg>'), w, h


def names_of(kind):
    if kind == "top":
        return [(f"{pose}_{k}", pose, k * 22.5) for pose in TOP for k in range(16)]
    return [("sleep_0", "sleep", 0)] if kind == "bed" else [(pose, pose, 0) for pose in FRONT]


CELLS = {"top": (42, 42), "bed": (36, 112), "front": (48, 78)}


def bake_people(path, kinds, zoom):
    """One zip with a small PNG per picture; the palette is made at run time."""
    from smart_ui.bake.bake import render
    todo = [(kind, style) for kind in kinds for style in STYLES]
    pictures = render([sheet(k, s, mode, CELLS[k]) for k, s in todo for mode in ("gray", "id")], zoom)
    wanted = np.array([[int(IDS[m][i:i + 2], 16) for i in (1, 3, 5)] for m in MATERIALS], np.float32)
    info = {}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for n, (kind, style) in enumerate(todo):
            gray, ids = pictures[2 * n], pictures[2 * n + 1]
            near = ((ids[:, :, None, :3] - wanted) ** 2).sum(3).argmin(2)
            near[ids[:, :, 3] < 128] = 0                                   # soft border = shadow color
            for _ in range(2):                                              # ... or its neighbour, at the edge of the body
                for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    side = np.roll(near, (dy, dx), (0, 1))
                    near = np.where((near == 0) & (side > 0) & (gray[:, :, 0] > 25) & (gray[:, :, 3] > 20), side, near)
            shade = np.clip(np.round(gray[:, :, 0] / 255 * (SHADES - 1)), 0, SHADES - 1).astype(int)
            level = np.clip(np.round(gray[:, :, 3] / 255 * 5), 0, 5).astype(int)
            index = np.where(level > 0, 1 + near * SHADES * 5 + shade * 5 + level - 1, 0).astype(np.uint8)
            cw, ch = CELLS[kind]
            for i, (name, _, _) in enumerate(names_of(kind)):
                x, y = round(i % 16 * cw * zoom), round(i // 16 * ch * zoom)
                part = index[y:y + int(ch * zoom), x:x + int(cw * zoom)]
                rows, cols = np.nonzero(part)
                y1, y2, x1, x2 = rows.min(), rows.max() + 1, cols.min(), cols.max() + 1
                ax, ay = (cw / 2, ch / 2 if kind == "top" else 14) if kind != "front" else (cw / 2, 74)
                im = Image.fromarray(part[y1:y2, x1:x2], "P")
                im.putpalette(bytes(768))
                data = io.BytesIO()
                im.save(data, "PNG")
                file = f"{style}_{name}"
                z.writestr(file, data.getvalue())
                info[file] = [int(round(x1 - ax * zoom)), int(round(y1 - ay * zoom))]
        z.writestr("where.json", json.dumps(info), compress_type=zipfile.ZIP_DEFLATED)
