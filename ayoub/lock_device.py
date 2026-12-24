"""lock_device.py - the Smart Door Lock (Ayoub's device).

    python lock_device.py              window + UDP discovery
    python lock_device.py --host 192.168.1.20
    python lock_device.py --headless   no window (tests)

Commands (protocol v1, see docs/PROTOCOL_SPEC.pdf)
    LOCK:UNLOCK              unlock from the app (trusted, no PIN)
    LOCK:LOCK                lock now
    LOCK:SET_AUTO_LOCK:<s>   re-lock by itself after s seconds (5-300)
    LOCK:KEYPAD:<pin>        a PIN typed on the keypad at the door
    LOCK:STATUS              just return the state

State sent in every ACK / EVT STATE
    state=LOCKED|UNLOCKED, auto_lock=<s>, keypad=OK|BLOCKED,
    wrong=<wrong PINs in a row>

Events
    EVT|0|LOCK:UNLOCKED:source=APP|KEYPAD
    EVT|0|LOCK:LOCKED:source=APP|AUTO|DEVICE
    EVT|0|LOCK:WRONG_PIN:tries=1      (2, 3 ...)
    EVT|0|LOCK:ALARM:reason=3 wrong PINs   -> keypad blocked 30 s

Security rules (what the teacher may ask about):
  * 3 wrong PINs in a row -> ALARM + keypad BLOCKED for 30 s. During that
    time even the right PIN is refused (E_STATE), so nobody can try all
    10 000 PINs quickly.
  * The PIN is never sent back in any state or log line.
  * A good PIN resets the wrong-PIN counter.
"""

from device_base import DeviceApp, run_device
from protocol import DeviceError, need_int

PIN = "1234"           # demo PIN (a real lock would store a hash)
MAX_TRIES = 3
BLOCK_SECONDS = 30


class SmartLock(DeviceApp):
    DEVICE_ID = "LOCK"
    TITLE = "Smart Door Lock"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.locked = True
        self.auto_lock = 30         # seconds before it locks again by itself
        self.relock_in = 0          # countdown while unlocked
        self.wrong = 0              # wrong PINs in a row
        self.blocked_for = 0        # keypad lockout countdown
        self.source = "APP"         # who sent the command (APP or DEVICE)
        self.typed = ""             # digits typed on the window keypad
        self.message = "Enter PIN"

    # ------------------------------------------------------------ state --
    def state(self):
        return {
            "state": "LOCKED" if self.locked else "UNLOCKED",
            "auto_lock": self.auto_lock,
            "keypad": "BLOCKED" if self.blocked_for > 0 else "OK",
            "wrong": self.wrong,
        }
        # The countdowns (relock_in, blocked_for) are NOT in the state on
        # purpose: they change every second and would send one EVT STATE
        # per second for nothing. Only the lock's own window shows them.

    # ---------------------------------------------------------- commands --
    def handle(self, cmd, params):
        if cmd == "UNLOCK":
            self._unlock(self.source)
        elif cmd == "LOCK":
            self._lock(self.source)
        elif cmd == "SET_AUTO_LOCK":
            self.auto_lock = need_int(params, 5, 300, "seconds")
        elif cmd == "KEYPAD":
            self._check_pin(params.strip())
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"LOCK has no command {cmd}")

    def _check_pin(self, pin):
        if self.blocked_for > 0:
            raise DeviceError("E_STATE", f"keypad blocked for {self.blocked_for} s")
        if not (pin.isdigit() and len(pin) == 4):
            raise DeviceError("E_BAD_PARAM", "PIN must be 4 digits")
        if pin == PIN:
            self.wrong = 0
            self._unlock("KEYPAD")
            return
        self.wrong += 1
        self.emit("WRONG_PIN", f"tries={self.wrong}")
        if self.wrong >= MAX_TRIES:
            self.wrong = 0
            self.blocked_for = BLOCK_SECONDS
            self.emit("ALARM", f"reason={MAX_TRIES} wrong PINs")
            raise DeviceError("E_AUTH", f"wrong PIN, keypad blocked {BLOCK_SECONDS} s")
        raise DeviceError("E_AUTH", f"wrong PIN ({MAX_TRIES - self.wrong} tries left)")

    def _unlock(self, source):
        if self.locked:
            self.locked = False
            self.emit("UNLOCKED", f"source={source}")
        self.relock_in = self.auto_lock      # (re)start the auto-lock timer

    def _lock(self, source):
        if not self.locked:
            self.locked = True
            self.emit("LOCKED", f"source={source}")
        self.relock_in = 0

    # -------------------------------------------------------- simulation --
    def tick(self):
        if self.blocked_for > 0:
            self.blocked_for -= 1
            if self.blocked_for == 0:
                self.message = "Enter PIN"
        if not self.locked:
            self.relock_in -= 1
            if self.relock_in <= 0:
                self._lock("AUTO")

    # --------------------------------------------------------------- UI --
    WINDOW = (464, 580)

    def build_ui(self, frame):
        # imported here so --headless works without Tk
        import tkinter as tk
        from smart_ui import images as I, theme as T, widgets as W
        from smart_ui.device_window import Stage
        s = self.stage = Stage(frame, "lock", 206, 330)
        s.pack(side="left")
        self.bolt = s.sprite("bolt_6", 132, 165, "w")
        self.bolt_out = 6.0                      # 6 = in the frame (locked), 0 = pulled back
        self.badge = s.create_image(T.px(61), T.px(128), image=I.icon("LOCK", 24, "on"))
        self.chip = s.chip(103, 292, "n")

        side = tk.Frame(frame, bg=T.BG)
        side.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.screen = tk.Label(side, bg="#07121c", font=T.mono(17), fg=T.CYAN, height=2, width=10,
                               highlightthickness=1, highlightbackground=T.LINE)
        self.screen.pack(fill="x")
        self.hint = W.label(side, "", 11, T.MUTED, anchor="w", justify="left", wraplength=T.px(215))
        self.hint.pack(fill="x", pady=(5, 3))
        pad = tk.Frame(side, bg=T.BG)
        pad.pack(fill="x")
        self.keys = []
        for i, k in enumerate(("1", "2", "3", "4", "5", "6", "7", "8", "9", "C", "0", "OK")):
            b = W.Button(pad, {"C": "CLEAR"}.get(k, k), lambda k=k: self._key(k), height=40, width=40,
                         size=11 if k == "C" else 15, kind="primary" if k == "OK" else "normal")
            b.grid(row=i // 3, column=i % 3, sticky="ew", padx=(0 if i % 3 == 0 else 5, 0), pady=(0, 5))
            pad.columnconfigure(i % 3, weight=1, uniform="k")
            self.keys.append(b)
        for key in "0123456789":                 # the computer keyboard works too
            self.root.bind(f"<KeyPress-{key}>", lambda e, k=key: self._key(k))
        self.root.bind("<BackSpace>", lambda e: self._key("C"))
        self.lock_btn = W.Button(side, "LOCK NOW (inside button)", self._inside_lock, height=34)
        self.lock_btn.pack(fill="x", pady=(2, 6))
        W.caption(side, "Auto-lock after").pack(anchor="w")
        self.auto_slider = W.Slider(side, 5, 300, lambda v: self.local_action("SET_AUTO_LOCK", v), " s")
        self.auto_slider.pack(fill="x")

    def _key(self, k):
        """A key of the keypad window was pressed."""
        if k == "C":
            self.typed = ""
        elif k == "OK":
            pin, self.typed = self.typed, ""
            # same code path as a KEYPAD command coming from the network
            error = self.local_action("KEYPAD", pin)
            self.message = "Welcome!" if error is None else error.detail
        elif len(self.typed) < 4:
            self.typed += k
        self.refresh_ui()

    def _inside_lock(self):
        self.source = "DEVICE"
        self.local_action("LOCK")
        self.source = "APP"

    def refresh_ui(self):
        from smart_ui import images as I, theme as T
        s, blocked = self.stage, self.blocked_for > 0
        color = T.RED if blocked else T.CYAN if self.locked else T.AMBER
        s.scene.fade("ring", 1.0, color)
        s.show_chip(self.chip, "LOCKED" if self.locked else "UNLOCKED", T.CYAN if self.locked else T.AMBER)
        s.itemconfigure(self.badge, image=I.icon("LOCK", 24, "on" if self.locked else "dim"))
        # the small screen of the keypad
        wrong = self.wrong > 0 and "wrong" in self.message
        if blocked:
            self.screen.config(text=f"BLOCKED {self.blocked_for} s", fg=T.RED, highlightbackground=T.RED)
        elif self.typed:
            self.screen.config(text="\u25cf " * len(self.typed) + "_ " * (4 - len(self.typed)), fg=T.CYAN, highlightbackground=T.CYAN)
        elif wrong:
            self.screen.config(text="WRONG PIN", fg=T.RED, highlightbackground=T.RED)
        elif not self.locked:
            self.screen.config(text="OPEN", fg=T.AMBER, highlightbackground=T.AMBER)
        else:
            self.screen.config(text="ENTER PIN", fg=T.CYAN, highlightbackground=T.LINE)
        if blocked:
            hint = f"{MAX_TRIES} wrong PINs. Even the right PIN is refused now."
        elif not self.locked:
            hint = f"Locks again by itself in {self.relock_in} s"
        elif self.wrong:
            hint = f"Wrong PINs: {self.wrong} of {MAX_TRIES} before the keypad blocks"
        else:
            hint = "4 digits, then OK"
        self.hint.config(text=hint, fg=T.RED if blocked or wrong else T.MUTED)
        for b in self.keys:
            b.config_state(enabled=not blocked)
        self.lock_btn.config_state(enabled=not self.locked)
        self.auto_slider.show(self.auto_lock)
        self.win.clock.play("bolt", self._animate)

    def _animate(self, dt):
        """The bolt slides to where the real lock is."""
        from smart_ui.animate import approach
        from smart_ui.motion import BOLT
        goal = 6 if self.locked else 0
        self.bolt_out = approach(self.bolt_out, goal, BOLT * dt)
        self.stage.change(self.bolt, f"bolt_{round(self.bolt_out)}")
        return self.stage.scene.step() or self.bolt_out != goal


if __name__ == "__main__":
    run_device(SmartLock)
