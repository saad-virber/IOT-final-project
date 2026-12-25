"""device_window.py - the window around every device.

    +--------------------------------------------+
    | icon  Smart TV                  [ LINKED ] |   header
    |        TV - Living room                    |
    |  +--------------------------------------+  |
    |  |        stage: the drawing            |  |   440 x 260 units
    |  +--------------------------------------+  |
    |  controls of the device                    |
    |  v  Channel 3                              |   what the last command did
    |  > 12:30:01  IN  CMD|7|TV:SET_CHANNEL:3    |   protocol messages
    +--------------------------------------------+

device_base.py creates it. A device only fills it in its build_ui().
"""

import tkinter as tk

from . import images as I
from . import theme as T
from . import widgets as W
from .animate import Clock
from .theme import px


class DeviceWindow:
    def __init__(self, root, device_id, title, size=(464, 560), geometry=None):
        T.setup(root, size)
        self.root = root
        root.title(f"{title} - {T.BRAND}")
        root.resizable(True, True)
        if geometry:
            root.geometry(geometry)
        self.clock = Clock(root)
        self._logo = I.picture("app_" + device_id)
        root.iconphoto(True, self._logo)

        head = tk.Frame(root, bg=T.BG)
        head.pack(fill="x", padx=px(12), pady=(px(9), px(7)))
        self._icon = tk.Label(head, image=I.icon(device_id, 24, "on"), bg=T.BG, bd=0)
        self._icon.pack(side="left", padx=(0, px(9)))
        W.label(head, title, 15, bold=True).pack(side="left")
        W.label(head, device_id, color=T.FAINT, font=T.display(12)).pack(side="left", padx=px(8), pady=(px(3), 0))
        self.link = W.Pill(head)
        self.link.pack(side="right")

        self.body = tk.Frame(root, bg=T.BG)              # the device draws in here
        self.body.pack(fill="x", padx=px(12))

        foot = tk.Frame(root, bg=T.BG)
        foot.pack(fill="both", expand=True, padx=px(12), pady=(px(6), px(10)))
        line = tk.Frame(foot, bg=T.BG)
        line.pack(fill="x")
        self.feedback_icon = tk.Label(line, bg=T.BG, bd=0, image=I.icon("wait", 14, "dim"))
        self.feedback_icon.pack(side="left", padx=(0, px(6)))
        self.feedback_text = W.label(line, "Ready", 11, T.MUTED, anchor="w")
        self.people_text = W.label(line, "", 11, T.FAINT)          # who is in this room now
        self.people_text.pack(side="right", padx=(px(8), 0))
        self.feedback_text.pack(side="left", fill="x", expand=True, pady=px(3))
        self.console = W.Console(foot, height=4, size=10, limit=200)
        self.console.pack(fill="both", expand=True)

    def show_link(self, connected):
        if connected:
            self.link.show("LINKED", T.GREEN, "link")
        else:
            self.link.show("NO LINK, RETRYING", T.RED, "offline")

    def feedback(self, text, ok=True):
        """What the last command did, or why it was refused."""
        self.feedback_icon.configure(image=I.icon("ok" if ok else "bad", 14, "good" if ok else "bad"))
        self.feedback_text.configure(text=text, fg=T.TEXT if ok else T.RED)

    def show_people(self, text):
        if self.people_text.cget("text") != text:
            self.people_text.configure(text=text)

    def add_log(self, line):
        """line = '12:30:01  IN  CMD|7|TV:ON'"""
        time, _, rest = line.partition("  ")
        kind = next((k for k in T.KIND if f" {k}|" in f" {rest}"), "dim")
        self.console.add((time + "  ", "time"), (rest, kind))


class Stage(tk.Canvas):
    """The drawing area. Positions are in units; px() makes them pixels."""

    def __init__(self, parent, scene=None, w=440, h=260):
        super().__init__(parent, width=px(w), height=px(h), bg=T.SURFACE, highlightthickness=1,
                         highlightbackground=T.LINE, bd=0)
        self.pictures = {}
        self.scene = I.Scene(self, scene) if scene else None

    def sprite(self, name, x, y, anchor="center", **more):
        return self.create_image(px(x), px(y), image=I.picture(name), anchor=anchor, **more)

    def change(self, item, name):
        """Show another picture on an item (only if it really changed)."""
        if self.pictures.get(item) != name:
            self.pictures[item] = name
            self.itemconfigure(item, image=I.picture(name))

    def words(self, x, y, text="", font=None, color=T.TEXT, anchor="center", **more):
        return self.create_text(px(x), px(y), text=text, font=font or T.text(11), fill=color, anchor=anchor, **more)

    def reading(self, x, y, name, size=26, color=T.TEXT, anchor="w"):
        """A small capital title with a big value under it. Returns the value item."""
        self.words(x, y, name.upper(), T.display(11), T.FAINT, anchor)
        return self.words(x, y + 8 + size * .55, "", T.display(size), color, anchor)

    def write(self, item, text, color=None):
        """Change a text, only if it is different (cheap to call every time)."""
        if self.itemcget(item, "text") != text:
            self.itemconfigure(item, text=text)
        if color and self.itemcget(item, "fill") != color:
            self.itemconfigure(item, fill=color)

    def place_at(self, item, x, y):
        self.coords(item, px(x), px(y))

    def chip(self, x, y, anchor="nw"):
        """A small status sign on the drawing. Use show_chip() to fill it."""
        return (self.create_image(px(x), px(y), anchor=anchor), self.create_text(px(x), px(y), font=T.text(10, True)), x, y, anchor)

    def show_chip(self, chip, text, color=T.CYAN):
        back, words, x, y, anchor = chip
        if self.pictures.get(back) == (text, color):
            return
        self.pictures[back] = (text, color)
        self.itemconfigure(words, text=text, fill=T.blend(color, "#ffffff", 0.35))
        x1, _, x2, _ = self.bbox(words)
        w, h = x2 - x1 + px(18), px(22)
        self.itemconfigure(back, image=I.panel(w, h, h // 2, T.blend(T.BG, color, 0.2), None, T.blend(T.BG, color, 0.6)),
                           state="normal" if text else "hidden")
        left = px(x) if "w" in anchor else px(x) - w if "e" in anchor else px(x) - w // 2
        self.coords(words, left + w // 2, px(y) + h // 2)
