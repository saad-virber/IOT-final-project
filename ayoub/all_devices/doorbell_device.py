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
        from smart_ui import theme as T, widgets as W
        from smart_ui.device_window import Stage
        from smart_ui.images import Scene
        s = self.stage = Stage(frame, "doorbell")
        s.pack()
        self.camera = Scene(s, "porch", T.px(18), T.px(18))
        self.person = s.sprite("visitor", 108, 214, "sw", state="hidden")
        s.words(30, 32, "\u25cf LIVE  FRONT DOOR", T.display(13), "#ffffff", "w")
        self.clock_text = s.words(278, 32, "", T.display(13), "#ffffff", "e")
        self.empty_text = s.words(154, 200, "nobody at the door", T.text(11, True), "#ffffff")
        self.photo_frame = s.create_rectangle(T.px(22), T.px(22), T.px(286), T.px(210), outline="#ffffff", width=T.px(8), state="hidden")
        self.info_text = s.words(20, 240, "", T.text(12), T.MUTED, "w")
        self.chip = s.chip(370, 230, "n")
        self.waves = [s.create_oval(0, 0, 1, 1, outline=T.AMBER, width=T.px(2), state="hidden") for _ in range(3)]
        self.wave_time = 0.0
        button = s.create_oval(T.px(342), T.px(134), T.px(398), T.px(190), outline="", fill="")     # the drawn button works
        s.tag_bind(button, "<Button-1>", lambda e: self.local_action("RING"))
        self.night_shown = None

        row = W.row(frame, 4)
        W.Button(row, "RING THE BELL", lambda: self.local_action("RING"), kind="primary", width=150).pack(side="left")
        W.Button(row, "TAKE A PHOTO", lambda: self.local_action("SNAPSHOT"), width=130).pack(side="left", padx=8)
        row = W.line(frame, "Night")
        self.night_row = W.Choice(row, ("ON", "OFF", "AUTO"), lambda m: self.local_action("SET_NIGHT_VISION", m))
        self.night_row.pack(fill="x")

    @staticmethod
    def _green(r, g, b):
        """Palette filter of the night camera: brightness only, in green."""
        light = [(a * 3 + c * 6 + d) // 10 for a, c, d in zip(r, g, b)]
        return [v // 5 for v in light], [min(255, v * 9 // 10 + 14) for v in light], [v * 2 // 5 for v in light]

    def refresh_ui(self):
        from smart_ui import theme as T
        s, night = self.stage, self.night_picture()
        if night != self.night_shown:
            self.night_shown = night
            self.camera.filter = self._green if night else None
            self.camera.show()
        s.change(self.person, "visitor_night" if night else "visitor")
        s.itemconfigure(self.person, state="normal" if self.visitor else "hidden")
        s.itemconfigure(self.empty_text, state="hidden" if self.visitor else "normal")
        s.itemconfigure(self.photo_frame, state="normal" if self.flash else "hidden")
        s.write(self.clock_text, time.strftime("%H:%M:%S"))
        s.write(self.info_text, f"Last ring  {self.last_ring}      Photos  {self.snapshots}      {'Night' if night else 'Day'} picture")
        s.show_chip(self.chip, "RINGING" if self.visitor > 5 else "VISITOR" if self.visitor else "QUIET",
                    T.AMBER if self.visitor else T.FAINT)
        s.scene.fade("ring", 1.0 if self.visitor else 0.25, T.AMBER if self.visitor else T.CYAN)
        self.night_row.show(self.night_vision)
        self.win.clock.play("ring", self._animate)

    def _animate(self, dt):
        """Rings run out of the button while the bell rings."""
        from smart_ui import theme as T
        from smart_ui.motion import RING_WAVES
        s, ringing = self.stage, self.visitor > 5
        changing = s.scene.step()
        self.wave_time += dt
        for i, wave in enumerate(self.waves):
            t = (self.wave_time * RING_WAVES + i / 3) % 1
            r = 30 + 34 * t
            s.coords(wave, T.px(370 - r), T.px(162 - r), T.px(370 + r), T.px(162 + r))
            s.itemconfigure(wave, state="normal" if ringing else "hidden", outline=T.blend(T.AMBER, "#1a2743", t))
        return ringing or changing


if __name__ == "__main__":
    run_device(DoorbellCamera)
