"""Smart curtain simulation. Run: python curtain_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_int


class SmartCurtain(DeviceApp):
    DEVICE_ID = "CURTAIN"
    TITLE = "Smart Curtain"
    SPEED = 25              # the motor moves 25 % per second

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.position = 0   # 0 = open, 100 = closed
        self.target = 0     # where the motor has to go
        self.drawn = 0      # position in the drawing, follows smoothly

    def state(self):
        return dict(position=self.position,
                    moving="YES" if self.position != self.target else "NO")

    def handle(self, cmd, params):
        if cmd in ("OPEN", "CLOSE", "STATUS"):
            if params.strip():
                raise DeviceError("E_BAD_PARAM", "command takes no parameters")
            if cmd != "STATUS":
                self.target = 0 if cmd == "OPEN" else 100
        elif cmd == "SET_POSITION":
            self.target = need_int(params, 0, 100, "position")
        else:
            raise DeviceError("E_UNKNOWN_CMD", f"CURTAIN has no command {cmd}")

    def tick(self):
        if self.position == self.target:
            return
        distance = self.target - self.position
        self.position += max(-self.SPEED, min(self.SPEED, distance))
        if self.position == self.target:
            self.emit("MOVED", f"position={self.position}")

    def build_ui(self, frame):
        import tkinter as tk
        self.canvas = tk.Canvas(frame, width=400, height=245, bg="#172333",
                                highlightthickness=0)
        self.canvas.pack(padx=8, pady=8)
        row = tk.Frame(frame)
        row.pack()
        tk.Button(row, text="OPEN", command=lambda: self.local_action("OPEN")).pack(side="left")
        for position in (25, 50, 75):
            tk.Button(row, text=f"{position}%", command=lambda p=position:
                      self.local_action("SET_POSITION", p)).pack(side="left")
        tk.Button(row, text="CLOSE", command=lambda: self.local_action("CLOSE")).pack(side="left")
        self.canvas.after(80, self._animate)

    def _animate(self):
        if self.drawn != self.position:
            self.drawn += max(-3, min(3, self.position - self.drawn))
            self.refresh_ui()
        self.canvas.after(80, self._animate)

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        # the window: sky, sun and grass
        c.create_rectangle(60, 25, 340, 185, fill="#7dd3fc", outline="")
        c.create_oval(255, 40, 295, 80, fill="#fde047", outline="")
        c.create_rectangle(60, 145, 340, 185, fill="#4ade80", outline="")
        c.create_line(200, 25, 200, 185, fill="#e2e8f0", width=5)
        c.create_rectangle(60, 25, 340, 185, outline="#e2e8f0", width=5)
        # two curtains: 15 px each when open, they meet in the middle when closed
        width = 15 + 130 * self.drawn / 100
        for left, right in ((55, 55 + width), (345 - width, 345)):
            c.create_rectangle(left, 20, right, 192, fill="#a1887f", outline="#6d4c41", width=2)
            for i in range(1, 5):
                x = left + (right - left) * i / 5
                c.create_line(x, 22, x, 190, fill="#8d6e63", width=2)
        c.create_line(45, 18, 355, 18, fill="#cbd5e1", width=6)
        moving = "MOVING" if self.position != self.target else "STOPPED"
        c.create_text(200, 220, text=f"{self.position}% closed  |  {moving}",
                      fill="#e2e8f0", font=("Segoe UI", 12, "bold"))


if __name__ == "__main__":
    run_device(SmartCurtain)
