"""layout.py - where to put the device windows, so that every title is visible."""

import os


def plan(count, screen_w, screen_h, wanted, scales, width=478, height=590, columns=4):
    """(scale, [(x, y), ...]) for `count` windows in rows of four.

    When the windows would hide more than half of each other, take a smaller
    scale (never bigger than `wanted`, the scale of the screen).
    """
    rows = max(1, -(-count // columns))
    for scale in sorted((s for s in scales if s <= wanted), reverse=True):
        w, h = round(width * scale), round(height * scale)
        step_x = max(40, min(w, (screen_w - w) // (columns - 1)))
        step_y = max(34, min(h, (screen_h - h) // max(1, rows - 1)))
        if rows == 1 or step_y >= h / 2:
            break                                  # at least half of each one is visible
    return scale, [(i % columns * step_x, i // columns * step_y) for i in range(count)]


def window_places(count):
    """The places for this screen. Programs started after this call use the same scale."""
    import tkinter as tk
    from . import theme
    theme.sharp_text()
    root = tk.Tk()
    root.withdraw()
    theme.setup(root)
    scale, places = plan(count, root.winfo_screenwidth(), root.winfo_screenheight() - 60,
                         theme.SCALE, theme.UI_SCALES)
    root.destroy()
    os.environ["SMART_UI_SCALE"] = str(scale)
    return places
