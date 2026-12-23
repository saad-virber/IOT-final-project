"""Small shared drawing helpers for the three appliance windows."""


def canvas_for(frame, width=380, height=240):
    import tkinter as tk
    canvas = tk.Canvas(frame, width=width, height=height, bg="#172333",
                       highlightthickness=0)
    canvas.pack(padx=8, pady=8)
    return canvas


def caption(canvas, text, y=220, color="#e2e8f0", size=12):
    canvas.create_text(190, y, text=text, fill=color,
                       font=("Segoe UI", size, "bold"))


def no_params(params):
    from protocol import DeviceError
    if params.strip():
        raise DeviceError("E_BAD_PARAM", "command takes no parameters")
