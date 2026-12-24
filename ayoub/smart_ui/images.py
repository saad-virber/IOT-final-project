"""images.py - pictures: files, re-lightable scenes, gauges and round corners.

Tkinter can only show a PNG as it is: no shadows, no light, no smooth
round shapes. We get them with one idea, using only the standard library:

    A PNG with a palette stores two things separately:
        IDAT  for every pixel, a color NUMBER (0..255)   <- heavy, never changes
        PLTE  for every number, its real color           <- 768 bytes, easy

    So to switch on a lamp we do not touch the pixels at all: we compute 256
    new colors, write a new PLTE and give the PNG to Tkinter again.

Three users of this idea:
    Scene     a room or a device that is lit by lamps (NAME.lit)
    Reveal    a gauge, a trail or water that fills up (NAME.map)
    panel()   a card or button with smooth round corners, made while running
"""

import functools
import json
import os
import struct
import tkinter as tk
import zipfile
import zlib

from . import theme as T

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
_clip = bytes(range(256)) + b"\xff" * 4096       # 300 -> 255: too much light stays white


# ------------------------------------------------------- PNG building blocks

def chunk(kind, data):
    """One PNG block: length, name, data, checksum."""
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def split_png(png):
    """Cut an indexed PNG around its palette -> (before, after)."""
    pos, before, after = 8, png[:8], b""
    while pos < len(png):
        size = struct.unpack(">I", png[pos:pos + 4])[0] + 12
        kind = png[pos + 4:pos + 8]
        if kind == b"IHDR":
            before += png[pos:pos + size]
        elif kind in (b"IDAT", b"IEND"):
            after += png[pos:pos + size]
        pos += size
    return before, after


# ------------------------------------------------------------ normal pictures

def folder(kind, scale):
    return os.path.join(ASSETS, f"{kind}-{scale:g}")


_cache = {}


def picture(name, kind="ui", scale=None):
    """A PhotoImage from assets, loaded once. kind = 'ui' or 'house'."""
    path = os.path.join(folder(kind, scale or T.SCALE), name + ".png")
    if path not in _cache:
        _cache[path] = tk.PhotoImage(file=path)
    return _cache[path]


def forget():
    """Empty the picture memory (called when a new Tk window starts)."""
    _cache.clear()
    panel.cache_clear()


def icon(name, size, color):
    """An icon; a device or scenario we have no drawing for gets a plain one."""
    try:
        return picture(f"i{size}_{name}_{color}")
    except tk.TclError:
        return picture(f"i{size}_{'device' if size != 24 or color in ('on', 'dim', 'off') else 'HOME'}_{color}")


# --------------------------------------------------------- scenes with lamps

class Scene:
    """A picture on a canvas that can be re-lit.

        room = Scene(canvas, "tv")
        room.light("glow", 0.8, "#4060ff")      # lamp, strength 0..1, color
        room.show()                             # compute the new colors

    With fade(), the light changes smoothly: call step() from the animation.
    """

    def __init__(self, canvas, name, x=0, y=0, kind="ui", scale=None, tags=()):
        self.canvas = canvas
        self.x, self.y, self.tags = x, y, (*tags, f"scene:{name}")
        self.items = []
        self.now, self.goal = {}, {}            # lamp -> [red, green, blue] strength 0..1
        self.filter = None                      # optional function(r, g, b) on the palette
        self.load(name, kind, scale or T.SCALE)

    def load(self, name, kind, scale):
        for item in self.items:
            self.canvas.delete(item)
        self.items, self.tiles = [], []
        with zipfile.ZipFile(os.path.join(folder(kind, scale), name + ".lit")) as z:
            info = json.loads(z.read("scene.json"))
            self.size = info["size"]
            for t in info["tiles"]:
                before, after = split_png(z.read(t["file"]))
                image = tk.PhotoImage(master=self.canvas)
                planes = {lamp: _planes(data) for lamp, data in t["lights"].items()}
                self.tiles.append((image, before, after, _planes(t["base"]), planes))
                self.items.append(self.canvas.create_image(self.x + t["x"], self.y + t["y"], anchor="nw",
                                                           image=image, tags=self.tags))
        for lamp in info["lights"]:
            self.now.setdefault(lamp, [0.0, 0.0, 0.0])
            self.goal.setdefault(lamp, [0.0, 0.0, 0.0])
        self.show()

    def light(self, lamp, strength, color="#ffffff"):
        """Set a lamp at once (then call show())."""
        self.fade(lamp, strength, color)
        self.now[lamp] = list(self.goal[lamp])

    def fade(self, lamp, strength, color="#ffffff"):
        """Set where a lamp must go; step() brings it there."""
        self.goal[lamp] = [strength * c / 255 for c in T.rgb(color)]

    def step(self, speed=0.34):
        """One animation frame. Returns True while something still changes."""
        moved = set()
        for lamp, goal in self.goal.items():
            now = self.now[lamp]
            if now != goal:
                for i in range(3):
                    now[i] += (goal[i] - now[i]) * speed
                    if abs(goal[i] - now[i]) < 0.02:
                        now[i] = goal[i]
                moved.add(lamp)
        if moved:
            self.show(moved)
        return bool(moved)

    def show(self, only=None):
        """New palette for every tile that sees one of the changed lamps."""
        for image, before, after, base, lights in self.tiles:
            if only is not None and only.isdisjoint(lights):
                continue
            out = []
            for i in range(3):                              # red, green, blue
                plane = base[i]
                for lamp, planes in lights.items():
                    power = int(self.now[lamp][i] * 256)
                    if power:                               # color = own color + light of each lamp
                        plane = [a + (b * power >> 8) for a, b in zip(plane, planes[i])]
                out.append([_clip[v] for v in plane])
            if self.filter:
                out = self.filter(*out)
            palette = bytearray(3 * len(out[0]))
            palette[0::3], palette[1::3], palette[2::3] = map(bytes, out)
            image.configure(data=before + chunk(b"PLTE", bytes(palette)) + after)


def _planes(text):
    """'rrggbbrrggbb...' -> ([r, r...], [g, g...], [b, b...])"""
    data = bytes.fromhex(text)
    return list(data[0::3]), list(data[1::3]), list(data[2::3])


# ------------------------------------------------- pictures that fill slowly

class Reveal:
    """A gauge / trail / water level: each pixel knows at which value it appears.

        ring = Reveal(canvas, "gauge", 200, 100)
        ring.show(0.4, "#4fe0ea", track="#1b2a47")    # 40 % filled
    """
    STEPS = 62

    def __init__(self, canvas, name, x, y, anchor="center", kind="ui", scale=None, tags=()):
        with open(os.path.join(folder(kind, scale or T.SCALE), name + ".map"), "rb") as f:
            self.before, self.after = split_png(f.read())
        self.image = tk.PhotoImage(master=canvas)
        self.item = canvas.create_image(x, y, anchor=anchor, image=self.image, tags=tags)
        self.last = None

    def show(self, value, color, track=None, strength=1.0, track_strength=1.0):
        """value 0..1; color: '#rrggbb' or function(position 0..1) -> color."""
        filled = round(max(0.0, min(1.0, value)) * self.STEPS)
        look = (filled, color, track, strength, track_strength)
        if look == self.last:
            return
        self.last = look
        colors, alphas = bytearray(3), bytearray(1)
        for step in range(self.STEPS):
            on = step < filled
            c = (color(step / (self.STEPS - 1)) if callable(color) else color) if on else track
            alpha = 0 if c is None else strength if on else track_strength
            for level in (1, 2, 3, 4):                       # 4 levels make smooth edges
                colors += bytes(T.rgb(c or "#000000"))
                alphas.append(int(255 * alpha * level / 4))
        self.image.configure(data=self.before + chunk(b"PLTE", bytes(colors))
                             + chunk(b"tRNS", bytes(alphas)) + self.after)


# ------------------------------------------------------ smooth round panels

@functools.lru_cache(maxsize=400)
def panel(w, h, radius, top, bottom=None, border=None, background=None):
    """A rectangle with smooth round corners, as a PhotoImage.

    top/bottom: colors of the soft vertical gradient. background: the color
    behind it (None = transparent corners).
    """
    w, h = max(2, int(w)), max(2, int(h))
    r = max(1, min(radius, w // 2, h // 2))
    c1, c2, edge = T.rgb(top), T.rgb(bottom or top), T.rgb(border or top)
    rows = []
    for y in range(h):
        t = y / (h - 1)
        fill = [a + (b - a) * t for a, b in zip(c1, c2)]
        line_color = edge if border else [min(255, v) for v in fill]
        dy = max(r - y - .5, y + .5 - (h - r), 0)            # how deep in a corner row
        left = b""
        for x in range(r):
            dx = r - x - .5
            depth = r - (dx * dx + dy * dy) ** .5 if dy > 0 else x + .5     # distance from the edge
            cover = max(0.0, min(1.0, depth + (.5 if dy > 0 else 1)))
            inside = max(0.0, min(1.0, depth - .5)) if border else 1.0
            color = [e + (f - e) * inside for e, f in zip(line_color, fill)]
            left += _pixel(color, cover, background)
        on_line = border and (y == 0 or y == h - 1)
        middle = _pixel(line_color if on_line else fill, 1.0, background)
        size = len(middle)
        right = b"".join(left[i:i + size] for i in range(len(left) - size, -1, -size))
        rows.append(b"\0" + left + middle * (w - 2 * r) + right)
    head = struct.pack(">IIBBBBB", w, h, 8, 2 if background else 6, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head)
           + chunk(b"IDAT", zlib.compress(b"".join(rows), 1)) + chunk(b"IEND", b""))
    return tk.PhotoImage(data=png)


def _pixel(color, cover, background):
    if background:
        return bytes(int(b + (c - b) * cover) for c, b in zip(color, T.rgb(background)))
    return bytes([int(v) for v in color] + [int(255 * cover)])
