"""people_view.py - draws the people of people.py on a canvas.

    crowd = Crowd(canvas, "top", "house", 1.15)
    crowd.show(name, look, x, y, light)        # one person at pixel (x, y)
    crowd.hide_others(names)                   # the people who are not here any more

The pictures (people.set, made by bake/art_people.py) have no colors, only
materials. dress() makes the palette: the clothes of the person times the light
of the room, so the same person is red under a red lamp and dark at night.
"""

import functools
import json
import os
import tkinter as tk
import zipfile

from . import images as I
from . import theme as T
from .people import FRONT, MATERIALS, SHADES

NIGHT = (0.40, 0.46, 0.60)                    # a room without a lamp
STREET = (0.62, 0.68, 0.84)                   # in front of the house

LOOKS = {        # style, skin, hair or scarf, top, legs
    "OWNER": ("short", "#c98f68", "#2b1f1a", "#22b3c1", "#33456b"),
    "GUEST1": ("long", "#e0ac86", "#5a3420", "#e0567a", "#3a3f5c"),
    "GUEST2": ("short", "#8d5a3c", "#1c1512", "#f0b64a", "#4a5f86"),
    "GUEST3": ("scarf", "#d9a27c", "#9a7be0", "#6c55b0", "#4a3f78"),
    "GUEST4": ("short", "#e6b793", "#8a5a30", "#5fae6e", "#55606e"),
    "GUEST5": ("scarf", "#c98f68", "#2f9a8c", "#c4574b", "#7a3a36"),
    "GUEST6": ("short", "#b87c55", "#2b1f1a", "#e8eef5", "#2f4f7a"),
    "GUEST7": ("long", "#c98f68", "#1f1614", "#ff8f4a", "#6a4a78"),
    "GUEST8": ("short", "#d9a27c", "#3a2a22", "#4b7fe0", "#8a8f9c"),
    "GUEST9": ("long", "#7c4d33", "#17110f", "#e9d04f", "#28705f"),
}
BLANKET = "#5b5490"
GREEN = "green"                               # the light of a night camera


@functools.lru_cache(maxsize=4)
def _set(path):
    """The people.set file: {name: (png before, png after)} and the corner of each picture."""
    with zipfile.ZipFile(path) as z:
        where = json.loads(z.read("where.json"))
        return {name: I.split_png(z.read(name)) for name in where}, where


ALPHA = bytes([0] + [51 * level for _ in range(len(MATERIALS) * SHADES) for level in (1, 2, 3, 4, 5)])


def dress(name, light, asleep=False):
    """The palette of a person: 6 materials x 8 shades x 5 levels of transparency.
    light = (red, green, blue) of the room, or GREEN."""
    _, skin, hair, top, legs = LOOKS[name]
    out, green = bytearray(3), light == GREEN
    if green:
        light = (1, 1, 1)
    for color in ("#000000", skin, hair, top, BLANKET if asleep else legs, "#f2ead8"):
        base = [c * k for c, k in zip(T.rgb(color), light)]
        for shade in range(SHADES):
            power = shade / (SHADES - 1) / 0.64                  # 0.64 = the real color
            r, g, b = [min(255, int(c * power)) for c in base]
            if green:                                            # like the green picture of the doorbell camera
                bright = (r * 3 + g * 6 + b) // 10
                r, g, b = bright // 5, min(255, bright * 9 // 10 + 14), bright * 2 // 5
            out += bytes((r, g, b)) * 5
    return bytes(out)


def lamp_light(strength, color):
    """The light of a room: (red, green, blue), in steps, so few pictures are needed."""
    if strength <= 0:
        return NIGHT
    lamp = [c / 255 for c in T.rgb(T.blend(color, "#ffffff", 0.35))]
    return tuple(round(min(1.05, n * 0.8 + 0.72 * strength * c), 1) for n, c in zip(NIGHT, lamp))


def pose_top(name, look):
    """Name of the picture from above: the pose now, and one of 16 directions."""
    action, t, turn = look.action, look.time + len(name) + ord(name[-1]) * 0.37, 0
    if action == "sleep":
        return "sleep_0"
    if action in ("walk", "run"):
        pose = ("walk1", "stand", "walk2", "stand")[int(t * (11 if action == "run" else 7)) % 4]
    elif action in ("dance", "wave"):
        pose = "dance1" if int(t * 2.4) % 2 else "dance2"
        turn = (int(t * 1.2) % 4 - 1.5) * 22 if action == "dance" else 0
    else:
        pose = action
    return f"{pose}_{round((look.heading + turn) / 22.5) % 16}"


def pose_front(name, look, back=False):
    """Name of the picture from the front (or of the back)."""
    action, t = look.action, look.time + ord(name[-1]) * 0.37
    if action in ("walk", "run"):
        pose = ("walk1", "stand", "walk2", "stand")[int(t * (11 if action == "run" else 7)) % 4]
        return "back_" + pose if back else pose
    if back:
        return "back_stand"
    if action == "sleep":
        return "asleep"
    if action == "dance":
        return "dance1" if int(t * 2.4) % 2 else "dance2"
    return action if action in FRONT else "stand"


class Crowd:
    """The people on one canvas. kind = 'top' or 'front'."""

    def __init__(self, canvas, file, folder="ui", scale=None, below=None):
        self.canvas, self.below = canvas, below            # below = item that stays in front of the people
        self.pictures, self.where = _set(os.path.join(I.folder(folder, scale or T.SCALE), file + ".set"))
        self.items, self.shown, self.worn = {}, {}, {}      # worn = the PhotoImage each person has on now
        self.made = {}                                      # (picture, person, light) -> PhotoImage

    def _picture(self, file, name, light):
        key = (file, name, light)
        image = self.made.pop(key, None)
        if image is None:
            before, after = self.pictures[file]
            data = (before + I.chunk(b"PLTE", dress(name, light, "sleep" in file)) + I.chunk(b"tRNS", ALPHA) + after)
            image = tk.PhotoImage(master=self.canvas, data=data)
            if len(self.made) > 600:                        # forget the picture used longest ago
                self.made.pop(next(iter(self.made)))
        self.made[key] = image
        return image

    def show(self, name, pose, x, y, light=(1.0, 1.0, 1.0)):
        """Put a person with the feet (front) or the middle (top) at pixel (x, y)."""
        file = f"{LOOKS[name][0]}_{pose}"
        dx, dy = self.where[file]
        place = (round(x) + dx, round(y) + dy)
        old = self.shown.get(name)
        if name not in self.items:
            self.items[name] = self.canvas.create_image(*place, anchor="nw")
            if self.below:
                self.canvas.tag_lower(self.items[name], self.below)
        item = self.items[name]
        if old is None or old[0] != (file, light):
            self.worn[name] = self._picture(file, name, light)
            self.canvas.itemconfigure(item, image=self.worn[name], state="normal")
        if old is None or old[1] != place:
            self.canvas.coords(item, *place)
        self.shown[name] = ((file, light), place)

    def keep(self, names):
        """Hide everybody who is not in `names`."""
        for name in list(self.shown):
            if name not in names:
                self.canvas.itemconfigure(self.items[name], state="hidden")
                del self.shown[name]

    def order(self, names):
        """Draw in this order: the last one is in front."""
        previous = None
        for name in names:
            if previous:
                self.canvas.tag_raise(self.items[name], self.items[previous])
            previous = name
