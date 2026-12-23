"""Doorbell camera simulation. Run: python doorbell_device.py"""
import time
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice


class DoorbellCamera(DeviceApp):
    DEVICE_ID = "DOORBELL"
    TITLE = "Doorbell Camera"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.night_vision = "AUTO"
        self.snapshots = 0
        self.last_ring = "-"
        self.visitor = 0        # seconds the visitor stays in the picture
        self.flash = 0          # 1 = a photo was just taken

    def state(self):
        return dict(night_vision=self.night_vision, snapshots=self.snapshots,
                    last_ring=self.last_ring)

    def handle(self, cmd, params):
        if cmd in ("RING", "SNAPSHOT", "STATUS"):
            if params.strip():
                raise DeviceError("E_BAD_PARAM", "command takes no parameters")
            if cmd == "RING":       # a visitor pressed the button: ring + photo
                self.last_ring = time.strftime("%H:%M:%S")
                self.visitor = 8
                self._photo()
                self.emit("RING", f"time={self.last_ring}")
            elif cmd == "SNAPSHOT":
                self._photo()
                self.emit("SNAPSHOT", f"count={self.snapshots}")
        elif cmd == "SET_NIGHT_VISION":
            self.night_vision = need_choice(params, ("ON", "OFF", "AUTO"), "mode")
        else:
            raise DeviceError("E_UNKNOWN_CMD", f"DOORBELL has no command {cmd}")

    def _photo(self):
        self.snapshots += 1
        self.flash = 1

    def tick(self):
        self.visitor = max(0, self.visitor - 1)
        self.flash = 0

    def night_picture(self):
        """AUTO switches the green night picture on between 18:00 and 06:00."""
        if self.night_vision == "AUTO":
            hour = time.localtime().tm_hour
            return hour >= 18 or hour < 6
        return self.night_vision == "ON"

    def build_ui(self, frame):
        import tkinter as tk
        self.canvas = tk.Canvas(frame, width=400, height=245, bg="#172333",
                                highlightthickness=0)
        self.canvas.pack(padx=8, pady=8)
        row = tk.Frame(frame)
        row.pack()
        tk.Button(row, text="RING", command=lambda: self.local_action("RING")).pack(side="left")
        tk.Button(row, text="SNAPSHOT",
                  command=lambda: self.local_action("SNAPSHOT")).pack(side="left")
        for mode in ("ON", "OFF", "AUTO"):
            tk.Button(row, text="Night " + mode, command=lambda m=mode:
                      self.local_action("SET_NIGHT_VISION", m)).pack(side="left")

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        night = self.night_picture()
        wall, ground, skin, coat = (("#14532d", "#052e16", "#86efac", "#22c55e") if night
                                    else ("#94a3b8", "#64748b", "#fcd9b6", "#ff8a65"))
        c.create_rectangle(20, 15, 290, 180, fill=wall, outline="")
        c.create_rectangle(20, 150, 290, 180, fill=ground, outline="")
        if self.visitor:
            c.create_oval(133, 45, 177, 89, fill=skin, outline="")
            c.create_rectangle(110, 95, 200, 180, fill=coat, outline="")
        else:
            c.create_text(155, 95, text="nobody at the door", fill="#e2e8f0")
        if self.flash:              # white frame = photo taken
            c.create_rectangle(24, 19, 286, 176, outline="white", width=9)
        c.create_rectangle(20, 15, 290, 180, outline="#cbd5e1", width=3)
        # the bell button beside the picture
        c.create_rectangle(315, 45, 375, 150, fill="#334155", outline="#94a3b8", width=2)
        c.create_oval(328, 55, 362, 89, fill="#0f172a", outline="#94a3b8", width=2)
        c.create_oval(330, 105, 360, 135, outline="white", width=2,
                      fill="#ef4444" if self.visitor else "#ff8a65")
        c.create_text(200, 205, text=f"Last ring: {self.last_ring}  |  Photos: {self.snapshots}",
                      fill="#e2e8f0", font=("Segoe UI", 12, "bold"))
        c.create_text(200, 228, text=f"Night vision: {self.night_vision}", fill="#e2e8f0")


if __name__ == "__main__":
    run_device(DoorbellCamera)
