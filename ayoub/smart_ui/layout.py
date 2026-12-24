"""layout.py - where to put the device windows, so that every title is visible."""


def window_places(count, width=478, height=590, columns=4):
    """[(x, y), ...] for `count` windows in rows of four, overlapping if needed."""
    import tkinter as tk
    from . import theme
    theme.sharp_text()
    root = tk.Tk()
    root.withdraw()
    theme.setup(root)
    w, h, screen_w, screen_h = theme.px(width), theme.px(height), root.winfo_screenwidth(), root.winfo_screenheight() - 60
    root.destroy()
    rows = max(1, -(-count // columns))
    step_x = max(40, min(w, (screen_w - w) // (columns - 1)))
    step_y = max(34, min(h, (screen_h - h) // max(1, rows - 1)))
    return [(i % columns * step_x, i // columns * step_y) for i in range(count)]
