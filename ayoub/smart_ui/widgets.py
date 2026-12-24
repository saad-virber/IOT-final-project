"""widgets.py - our own buttons, sliders, cards ... drawn on small canvases.

The standard Tk widgets look different on every computer. These use the
colors of theme.py and the smooth panels of images.py. They also work with
the keyboard (Tab to reach, Space/Enter to press, arrows on a slider).
"""

import tkinter as tk

from . import images as I
from . import theme as T
from .theme import px


def behind(widget):
    """The background color of the parent (our corners are drawn over it)."""
    return widget.cget("bg")


def label(parent, text="", size=11, color=T.TEXT, bold=False, font=None, **more):
    return tk.Label(parent, text=text, fg=color, bg=behind(parent), font=font or T.text(size, bold),
                    bd=0, padx=0, pady=0, **more)


def caption(parent, text, color=T.FAINT):
    """Small capital title of a section."""
    return label(parent, text.upper(), color=color, font=T.display(11))


def row(parent, pady=0, padx=0, **pack):
    f = tk.Frame(parent, bg=behind(parent))
    f.pack(fill="x", pady=pady, padx=padx, **pack)
    return f


def line(parent, title, pady=3, width=9):
    """A row that starts with a small title; put the control in it."""
    f = row(parent, pady=px(pady))
    label(f, title.upper(), color=T.FAINT, font=T.display(11), width=width, anchor="w").pack(side="left")
    return f


# ------------------------------------------------------------------ button --

class Button(tk.Canvas):
    """kind: 'normal', 'primary' (cyan), 'danger' (red), 'violet'.  selected = lit."""
    LOOKS = {     # kind: (fill, text) at rest
        "normal": (T.RAISED, T.TEXT), "primary": (T.CYAN, "#06202a"),
        "danger": ("#3a1f33", "#ffb3b8"), "violet": (T.VIOLET, "#140c2e"),
    }

    def __init__(self, parent, text="", command=None, kind="normal", icon=None, width=None, height=30,
                 size=11, mono=False, dot=None):
        self.text, self.command, self.kind, self.icon, self.dot = text, command, kind, icon, dot
        self.font = T.mono(size) if mono else T.text(size, True)
        from tkinter import font as tkfont
        need = tkfont.Font(root=parent, font=self.font).measure(text)
        extra = px(20) if icon or dot else 0
        self.w = px(width) if width else need + extra + px(24)
        self.h = px(height)
        super().__init__(parent, width=self.w, height=self.h, bg=behind(parent), highlightthickness=0, bd=0,
                         takefocus=1, cursor="hand2")
        self.selected = self.hover = self.pressed = False
        self.enabled = True
        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False, pressed=False))
        self.bind("<ButtonPress-1>", lambda e: (self.focus_set(), self._set(pressed=True)))
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Configure>", self._resized)
        for key in ("<Return>", "<space>"):
            self.bind(key, lambda e: self.press())
        self.bind("<FocusIn>", lambda e: self.draw())
        self.bind("<FocusOut>", lambda e: self.draw())
        self.draw()

    def _resized(self, event):
        if event.width != self.w:
            self.w = event.width
            self.draw()

    def _set(self, **flags):
        self.__dict__.update(flags)
        self.draw()

    def _release(self, event):
        was, self.pressed = self.pressed, False
        self.draw()
        if was and 0 <= event.x < self.w and 0 <= event.y < self.h:
            self.press()

    def press(self):
        if self.enabled and self.command:
            self.command()

    def config_state(self, selected=None, enabled=None, text=None, kind=None):
        """Change the look; does nothing if nothing changed."""
        new = (self.selected if selected is None else bool(selected), self.enabled if enabled is None else bool(enabled),
               self.text if text is None else text, self.kind if kind is None else kind)
        if new != (self.selected, self.enabled, self.text, self.kind):
            self.selected, self.enabled, self.text, self.kind = new
            self.configure(cursor="hand2" if self.enabled else "arrow")
            self.draw()

    def draw(self):
        fill, ink = self.LOOKS[self.kind]
        border = T.LINE
        if self.kind == "normal" and self.selected:
            fill, ink, border = "#17455a", "#c9fbff", T.CYAN
        elif self.kind != "normal":
            border = T.blend(fill, "#ffffff", 0.25)
        if self.hover and self.enabled:
            fill = T.blend(fill, "#ffffff", 0.08)
        if self.pressed and self.enabled:
            fill = T.blend(fill, "#000000", 0.2)
        if not self.enabled:
            fill, ink, border = T.SURFACE, T.OFF, T.LINE_SOFT
        if self.focus_get_safe():
            border = T.TEXT
        self.delete("all")
        self.create_image(0, 0, anchor="nw", image=I.panel(self.w, self.h, px(7), T.blend(fill, "#ffffff", 0.05), fill,
                                                           border, behind(self)))
        words = self.create_text(self.w // 2, self.h // 2, text=self.text, fill=ink, font=self.font)
        if self.icon or self.dot:
            shift = px(9) if self.text else 0
            left = self.bbox(words)[0] - px(2) if self.text else self.w // 2
            if self.dot:
                self.create_oval(left - px(4), self.h // 2 - px(4), left + px(4), self.h // 2 + px(4),
                                 fill=self.dot if self.enabled else T.OFF, outline="")
            else:
                color = "off" if not self.enabled else "dark" if self.kind in ("primary", "violet") else "on" if self.selected else "text"
                self.create_image(left, self.h // 2, image=I.icon(self.icon, 14, color))
            self.move(words, shift, 0)

    def focus_get_safe(self):
        try:
            return self.focus_get() is self and self.enabled
        except KeyError:            # focus is in a system dialog
            return False


class Choice(tk.Frame):
    """A row of buttons where the current value is lit: mode, speed, room ..."""

    def __init__(self, parent, options, command, labels=None, height=28, size=11, dots=None, per_row=None):
        super().__init__(parent, bg=behind(parent))
        self.buttons = {}
        per_row = per_row or len(options)
        for i, option in enumerate(options):
            b = Button(self, (labels or {}).get(option, str(option)), lambda o=option: command(o),
                       height=height, size=size, dot=(dots or {}).get(option), width=20)
            b.grid(row=i // per_row, column=i % per_row, sticky="ew", padx=(0 if i % per_row == 0 else px(4), 0),
                   pady=(0 if i < per_row else px(4), 0))
            self.columnconfigure(i % per_row, weight=1, uniform="same")
            self.buttons[option] = b

    def show(self, value, enabled=None):
        for option, b in self.buttons.items():
            b.config_state(selected=str(option) == str(value), enabled=enabled)


# ------------------------------------------------------------------ slider --

class Slider(tk.Canvas):
    """Drag to choose a number. command(value) runs when you let go."""

    def __init__(self, parent, low, high, command, unit="", color=T.CYAN, width=160, height=26, live=None):
        super().__init__(parent, width=px(width), height=px(height), bg=behind(parent), highlightthickness=0, bd=0,
                         takefocus=1, cursor="sb_h_double_arrow")
        self.low, self.high, self.command, self.unit, self.color, self.live = low, high, command, unit, color, live
        self.value, self.dragging, self.enabled = low, False, True
        self.bind("<ButtonPress-1>", self._drag)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._drop)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Left>", lambda e: self._step(-1))
        self.bind("<Right>", lambda e: self._step(1))
        self.bind("<FocusIn>", lambda e: self.draw())
        self.bind("<FocusOut>", lambda e: self.draw())

    def show(self, value, color=None, enabled=True):
        """Show the value the device reports (ignored while you drag)."""
        if self.dragging:
            return
        new = (int(value), color or self.color, enabled)
        if new != (self.value, self.color, self.enabled):
            self.value, self.color, self.enabled = new
            self.draw()

    def _step(self, d):
        if self.enabled:
            self.value = max(self.low, min(self.high, self.value + d))
            self.draw()
            self.command(self.value)

    def _drag(self, event):
        if not self.enabled:
            return
        self.focus_set()
        self.dragging = True
        a, b = self._ends()
        share = max(0, min(1, (event.x - a) / max(1, b - a)))
        self.value = round(self.low + share * (self.high - self.low))
        self.draw()
        if self.live:
            self.live(self.value)

    def _drop(self, event):
        if self.dragging:
            self.dragging = False
            self.command(self.value)

    def _ends(self):
        return px(9), self.winfo_width() - px(50)

    def draw(self):
        self.delete("all")
        a, b = self._ends()
        y = self.winfo_height() // 2
        x = a + (b - a) * (self.value - self.low) / max(1, self.high - self.low)
        color = self.color if self.enabled else T.OFF
        self.create_line(a, y, b, y, fill=T.LINE, width=px(5), capstyle="round")
        if x > a:
            self.create_line(a, y, x, y, fill=color, width=px(5), capstyle="round")
        d = px(16)
        ring = T.TEXT if self.focus_get() is self or self.dragging else color
        self.create_image(x, y, image=I.panel(d, d, d // 2, T.SURFACE, None, ring, None))
        self.create_oval(x - px(3), y - px(3), x + px(3), y + px(3), fill=color, outline="")
        self.create_text(self.winfo_width() - px(2), y, anchor="e", text=f"{self.value}{self.unit}",
                         fill=T.TEXT if self.enabled else T.OFF, font=T.text(11, True))


# ------------------------------------------------------------------- cards --

class Card(tk.Canvas):
    """A panel with round corners. Put widgets in card.body."""

    def __init__(self, parent, fill=T.RAISED, border=T.LINE, pad=10, radius=9):
        super().__init__(parent, bg=behind(parent), highlightthickness=0, bd=0, height=px(30), width=px(50))
        self.fill, self.border, self.pad, self.radius = fill, border, px(pad), px(radius)
        self.back = self.create_image(0, 0, anchor="nw")
        self.body = tk.Frame(self, bg=fill)
        self.window = self.create_window(self.pad, self.pad, anchor="nw", window=self.body)
        self.size = None
        self.bind("<Configure>", self._layout)
        self.body.bind("<Configure>", self._layout)

    def _layout(self, _event=None):
        w = self.winfo_width()
        h = self.body.winfo_reqheight() + 2 * self.pad
        if w < 10:
            return
        if self.winfo_reqheight() != h:
            self.configure(height=h)
        self.itemconfigure(self.window, width=w - 2 * self.pad)
        if self.size != (w, h, self.border):
            self.size = (w, h, self.border)
            self.itemconfigure(self.back, image=I.panel(w, h, self.radius, self.fill, None,
                                                        self.border, behind(self)))

    def outline(self, color):
        if color != self.border:
            self.border = color
            self._layout()


class Pill(tk.Canvas):
    """A small status sign: icon + word (never only a color)."""

    def __init__(self, parent, height=22):
        super().__init__(parent, bg=behind(parent), highlightthickness=0, bd=0, height=px(height), width=px(40))
        self.h, self.last = px(height), None

    def show(self, text, color, icon=None):
        if (text, color, icon) == self.last:
            return
        self.last = (text, color, icon)
        self.delete("all")
        words = self.create_text(0, self.h // 2, anchor="e", text=text, fill=T.blend(color, "#ffffff", 0.35), font=T.text(10, True))
        x1, _, x2, _ = self.bbox(words)
        w = x2 - x1 + px(18) + (px(18) if icon else 0)
        self.configure(width=w)
        self.coords(words, w - px(9), self.h // 2)
        fill = T.blend(T.BG, color, 0.2)
        self.create_image(0, 0, anchor="nw", image=I.panel(w, self.h, self.h // 2, fill, None, T.blend(T.BG, color, 0.55), behind(self)))
        if icon:
            name = {T.GREEN: "good", T.RED: "bad", T.AMBER: "amber", T.CYAN: "on", T.VIOLET: "violet"}.get(color, "dim")
            self.create_image(px(15), self.h // 2, image=I.icon(icon, 14, name))
        self.tag_raise(words)


class Bar(tk.Canvas):
    """A thin progress bar."""

    def __init__(self, parent, height=6):
        super().__init__(parent, bg=behind(parent), highlightthickness=0, bd=0, height=px(height), width=px(60))
        self.share, self.color = 0, T.CYAN
        self.bind("<Configure>", lambda e: self.draw())

    def show(self, share, color=T.CYAN):
        self.share, self.color = share, color
        self.draw()

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w > 4:
            self.create_image(0, 0, anchor="nw", image=I.panel(w, h, h // 2, T.LINE_SOFT, None, None, behind(self)))
            if self.share > 0:
                self.create_image(0, 0, anchor="nw", image=I.panel(max(h, int(w * self.share)), h, h // 2, self.color, None, None, behind(self)))


# ------------------------------------------------------------------ others --

class Scroll(tk.Frame):
    """A column that can be longer than the window. Put widgets in .body."""

    def __init__(self, parent):
        super().__init__(parent, bg=behind(parent))
        self.canvas = tk.Canvas(self, bg=behind(parent), highlightthickness=0, bd=0, width=px(80), height=px(80))
        self.thumb = tk.Canvas(self, bg=behind(parent), highlightthickness=0, bd=0, width=px(8), height=1)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.thumb.pack(side="right", fill="y")
        self.body = tk.Frame(self.canvas, bg=behind(parent))
        self.window = self.canvas.create_window(0, 0, anchor="nw", window=self.body)
        self.canvas.configure(yscrollcommand=self._moved)
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=(0, 0, 1, self.body.winfo_reqheight())))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.window, width=e.width - px(4)))
        self.thumb.bind("<B1-Motion>", self._drag)
        self.thumb.bind("<Button-1>", self._drag)
        self.bind("<Enter>", self._wheel_on)
        self.bind("<Leave>", self._wheel_off)

    def _wheel_on(self, _e):
        self.bind_all("<MouseWheel>", lambda e: self._scroll(-1 if e.delta > 0 else 1))
        self.bind_all("<Button-4>", lambda e: self._scroll(-1))
        self.bind_all("<Button-5>", lambda e: self._scroll(1))

    def _wheel_off(self, _e):
        x, y = self.winfo_pointerxy()
        x, y = x - self.winfo_rootx(), y - self.winfo_rooty()
        if 0 <= x < self.winfo_width() and 0 <= y < self.winfo_height():
            return                                         # only moved to a widget inside
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.unbind_all(event)

    def _scroll(self, way):
        if self.body.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(way * 2, "units")

    def _moved(self, first, last):
        first, last = float(first), float(last)
        self.thumb.delete("all")
        if last - first < 0.999:
            h = self.thumb.winfo_height()
            self.thumb.create_line(px(5), first * h + px(4), px(5), last * h - px(4), fill=T.OFF, width=px(4), capstyle="round")

    def _drag(self, event):
        first, last = self.canvas.yview()
        self.canvas.yview_moveto(event.y / max(1, self.thumb.winfo_height()) - (last - first) / 2)

    def top(self):
        self.canvas.yview_moveto(0)

    def reveal(self, widget):
        """Scroll until `widget` is at the top."""
        self.update_idletasks()
        self.canvas.yview_moveto(widget.winfo_y() / max(1, self.body.winfo_reqheight()))


class Entry(tk.Frame):
    """A text field with a border that lights up when you type in it."""

    def __init__(self, parent, variable, on_return=None, width=10, mono=True):
        super().__init__(parent, bg=T.LINE, padx=1, pady=1)
        inside = tk.Frame(self, bg=T.BG, padx=px(7), pady=px(5))
        inside.pack(fill="both", expand=True)
        self.entry = tk.Entry(inside, textvariable=variable, width=width, bg=T.BG, fg=T.TEXT, insertbackground=T.CYAN,
                              relief="flat", bd=0, highlightthickness=0, font=T.mono(11) if mono else T.text(11),
                              selectbackground=T.TEAL, selectforeground=T.TEXT)
        self.entry.pack(fill="both", expand=True)
        self.entry.bind("<FocusIn>", lambda e: self.configure(bg=T.CYAN))
        self.entry.bind("<FocusOut>", lambda e: self.configure(bg=T.LINE))
        if on_return:
            self.entry.bind("<Return>", lambda e: on_return())


class Console(tk.Frame):
    """Read-only text with colors, for protocol messages."""

    def __init__(self, parent, height=6, size=10, limit=1200):
        super().__init__(parent, bg=T.LINE_SOFT, padx=1, pady=1)
        self.limit = limit
        self.text = tk.Text(self, height=height, width=20, bg="#080f1d", fg=T.MUTED, font=T.mono(size), relief="flat", bd=0,
                            highlightthickness=0, padx=px(8), pady=px(5), wrap="char", cursor="arrow", takefocus=0,
                            spacing1=px(1), spacing3=px(1), selectbackground=T.TEAL, selectforeground=T.TEXT)
        self.bar = tk.Canvas(self, bg="#080f1d", highlightthickness=0, bd=0, width=px(7), height=1)
        self.bar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        self.text.configure(yscrollcommand=self._moved)
        self.text.bind("<Key>", lambda e: None if e.state & 4 or e.keysym in ("Up", "Down", "Prior", "Next") else "break")
        for name, color in {**T.KIND, "time": T.FAINT, "dim": T.FAINT, "bright": T.TEXT}.items():
            self.text.tag_configure(name, foreground=color)
        self.bar.bind("<Button-1>", self._drag)
        self.bar.bind("<B1-Motion>", self._drag)

    def _moved(self, first, last):
        first, last = float(first), float(last)
        self.bar.delete("all")
        if last - first < 0.999:
            h = self.bar.winfo_height()
            self.bar.create_line(px(3), first * h + 3, px(3), max(first * h + 8, last * h - 3), fill=T.OFF, width=px(3), capstyle="round")

    def _drag(self, event):
        self.text.yview_moveto(event.y / max(1, self.bar.winfo_height()))

    def add(self, *pieces):
        """add(("12:30:01 ", "time"), ("CMD ", "CMD"), ...) = one line."""
        at_end = self.text.yview()[1] > 0.995              # do not jump if you scrolled up to read
        self.text.insert("end", *[v for text, tag in pieces for v in (text, (tag,) if isinstance(tag, str) else tag)], "\n")
        lines = int(self.text.index("end-1c").split(".")[0])
        if lines > self.limit:
            self.text.delete("1.0", f"{lines - self.limit + 100}.0")
        if at_end:
            self.text.see("end")

    def clear(self):
        self.text.delete("1.0", "end")
