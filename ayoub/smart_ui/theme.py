"""theme.py - colors, letters and sizes of the whole project (one place only).

Every window imports its colors, fonts and sizes from here, so all the
programs look like one product. Change a value here and it changes everywhere.
"""

import os
import sys

BRAND = "DAR"                          # "home" in Arabic
TAGLINE = "Smart home control"

# ------------------------------------------------------------------ colors
BG = "#0a1222"            # window background: midnight navy
SURFACE = "#101b31"       # panels
RAISED = "#17253f"        # cards and buttons
HOVER = "#1f3152"
LINE = "#27395b"          # thin borders
LINE_SOFT = "#1b2a47"
SHEET_BG = "#0e172b"      # around the floor plan

TEXT = "#e6eef9"
MUTED = "#9db0cc"         # secondary text
FAINT = "#7389a9"         # captions
OFF = "#53668a"           # offline things

CYAN = "#4fe0ea"          # active control
TEAL = "#1d8f9c"
VIOLET = "#a78bfa"        # scenarios and rules
AMBER = "#ffb454"         # light, warnings, heating
GREEN = "#4fd6a0"         # success
RED = "#ff7b83"           # failure

LAMP = {"WARM": "#ffc06f", "COOL": "#cfe6ff", "RED": "#ff4a4a", "BLUE": "#3f7bff"}   # LIGHT colors
KIND = {"CMD": CYAN, "ACK": GREEN, "ERR": RED, "EVT": AMBER, "HELLO": VIOLET, "INFO": FAINT}


def rgb(color):
    """'#4fe0ea' -> (79, 224, 234)"""
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def blend(c1, c2, t):
    """Mix two colors: t=0 gives c1, t=1 gives c2."""
    return "#" + "".join(f"{round(a + (b - a) * t):02x}" for a, b in zip(rgb(c1), rgb(c2)))


def air_color(pm25):
    """Same limits as the purifier's AUTO mode: good < 35 <= medium < 75 <= bad."""
    return GREEN if pm25 < 35 else AMBER if pm25 < 75 else RED


def air_word(pm25):
    return "GOOD" if pm25 < 35 else "MEDIUM" if pm25 < 75 else "BAD"


# ------------------------------------------------------------------- sizes
SCALE = 1.0               # 1.0 = 100 % display; set by setup()


def px(n):
    """Design units -> screen pixels (a 125 % Windows display gives n * 1.25)."""
    return int(round(n * SCALE))


UI_SCALES = (1, 1.25, 1.5)


def setup(root, need=(0, 0), big_screen=False):
    """Call once, just after tk.Tk(): choose the scale and the fonts.

    need = the size this window wants, in design units. On a small screen
    the scale goes down until the window fits. big_screen: on a Full HD
    screen use at least 125 %, so the back of the classroom can read it.
    """
    global SCALE
    forced = os.environ.get("SMART_UI_SCALE")          # set by layout.py and the tests
    wanted = float(forced) if forced else root.winfo_fpixels("1i") / 96 if sys.platform == "win32" else 1
    if big_screen and not forced and root.winfo_screenwidth() >= 1880:
        wanted = max(wanted, 1.25)
    fits = [s for s in UI_SCALES if s <= wanted + 0.05
            and need[0] * s <= root.winfo_screenwidth() and need[1] * s <= root.winfo_screenheight() - 70]
    SCALE = fits[-1] if fits else 1
    _choose_fonts(root)
    from . import images
    images.forget()                                    # pictures belong to one Tk window
    root.configure(bg=BG)


def sharp_text():
    """Windows: draw at the real resolution (otherwise the window is blurry)."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass                                       # old Windows: only less sharp


def taskbar_button(name):
    """Windows: give this window its own taskbar button, with our icon and not
    the one of Python. Call it before tk.Tk()."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"SmartHome.DAR.{name}")
        except (AttributeError, OSError):
            pass


# ------------------------------------------------------------------- fonts
_families = {"text": "Segoe UI", "display": "Bahnschrift", "mono": "Consolas"}
_choices = {      # first one that exists on this computer
    "text": ("Segoe UI", "Open Sans", "Helvetica Neue", "DejaVu Sans"),
    "display": ("Bahnschrift", "DejaVu Sans Condensed", "DIN Alternate", "Segoe UI", "DejaVu Sans"),
    "mono": ("Cascadia Mono", "Consolas", "Menlo", "DejaVu Sans Mono"),
}


def _choose_fonts(root):
    from tkinter import font
    have = set(font.families(root))
    for role, names in _choices.items():
        _families[role] = next((n for n in names if n in have), "TkDefaultFont")


def text(size=10, bold=False):
    """Normal text. Sizes are pixels at 100 % (negative = pixels for Tk)."""
    return (_families["text"], -px(size), "bold" if bold else "normal")


def display(size=24, bold=False):
    """Big readings and small capital titles: an engineering (DIN) letter."""
    return (_families["display"], -px(size), "bold" if bold else "normal")


def mono(size=11):
    return (_families["mono"], -px(size))
