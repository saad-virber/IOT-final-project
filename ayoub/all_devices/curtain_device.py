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

    PLEATS = 11             # folds on each side of the window

    def build_ui(self, frame):
        from smart_ui import theme as T, widgets as W
        from smart_ui.device_window import Stage
        s = self.stage = Stage(frame, "curtain")
        s.pack()
        self.left, self.right = [], []
        for i in range(self.PLEATS):
            self.left.append(s.sprite(f"pleat_{i % 2}", 0, 0, "nw"))
            self.right.append(s.sprite(f"pleat_{i % 2}", 0, 0, "ne"))
        s.sprite("rod", 220, 14)
        self.chip = s.chip(220, 231, "n")

        row = W.line(frame, "Closed")
        self.slider = W.Slider(row, 0, 100, lambda v: self.local_action("SET_POSITION", v), "%")
        self.slider.pack(fill="x")
        row = W.line(frame, "")
        self.preset_row = W.Choice(row, (0, 25, 50, 75, 100), self._preset,
                                   labels={0: "OPEN", 25: "25%", 50: "50%", 75: "75%", 100: "CLOSE"})
        self.preset_row.pack(fill="x")

    def _preset(self, position):
        if position in (0, 100):
            self.local_action("OPEN" if position == 0 else "CLOSE")
        else:
            self.local_action("SET_POSITION", position)

    def refresh_ui(self):
        from smart_ui import theme as T
        moving = self.position != self.target
        word = "OPEN" if self.position == 0 else "CLOSED" if self.position == 100 else f"{self.position}% CLOSED"
        self.stage.show_chip(self.chip, f"MOVING TO {self.target}%" if moving else word, T.AMBER if moving else T.CYAN)
        self.slider.show(self.target)
        self.preset_row.show(self.target)
        self._draw_curtain()
        self.win.clock.play("curtain", self._animate)

    def _draw_curtain(self):
        """The folds move apart when the curtain closes, and daylight goes."""
        gap = 2.6 + (15.2 - 2.6 - 2.3) * self.drawn / 100      # distance between two folds
        for i in range(self.PLEATS):
            self.stage.place_at(self.left[i], 68 + i * gap, 16)
            self.stage.place_at(self.right[i], 372 - i * gap, 16)
        self.stage.scene.light("day", 1 - self.drawn / 100, "#fff3dc")
        self.stage.scene.show()

    def _animate(self, dt):
        from smart_ui.animate import approach
        from smart_ui.motion import CURTAIN
        if self.drawn == self.position:
            return False
        self.drawn = approach(self.drawn, self.position, CURTAIN * dt)
        self._draw_curtain()
        return True


if __name__ == "__main__":
    run_device(SmartCurtain)
