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
    def build_ui(self, frame):
        import tkinter as tk     # imported here so --headless works without Tk
        frame.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(frame, width=230, height=300, bg="#263238", highlightthickness=0)
        self.canvas.grid(row=0, column=0, rowspan=2, padx=(0, 10))

        pad = tk.Frame(frame, bg="#37474f", padx=8, pady=8)
        pad.grid(row=0, column=1, sticky="n")
        self.screen = tk.Label(pad, text="", width=16, font=("Consolas", 14, "bold"),
                               bg="#102027", fg="#80cbc4", pady=6)
        self.screen.grid(row=0, column=0, columnspan=3, pady=(0, 6))
        keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "C", "0", "OK"]
        for i, k in enumerate(keys):
            tk.Button(pad, text=k, width=4, height=1, font=("Segoe UI", 12, "bold"),
                      command=lambda k=k: self._key(k)).grid(row=1 + i // 3, column=i % 3, padx=2, pady=2)

        side = tk.Frame(frame)
        side.grid(row=1, column=1, sticky="n", pady=8)
        tk.Button(side, text="Lock now (inside button)", command=self._inside_lock).pack(fill="x")
        self.info = tk.Label(side, text="", justify="left", font=("Segoe UI", 10))
        self.info.pack(fill="x", pady=6)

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
        c = self.canvas
        c.delete("all")
        blocked = self.blocked_for > 0
        color = "#e53935" if self.locked else "#43a047"
        if blocked:
            color = "#ff6f00"
        # door frame + door (drawn open as a thin trapezoid when unlocked)
        c.create_rectangle(40, 30, 190, 290, outline="#90a4ae", width=6)
        if self.locked:
            c.create_rectangle(46, 36, 184, 284, fill="#8d6e63", outline="")
            c.create_oval(160, 150, 174, 164, fill="#ffd54f", outline="")
            c.create_rectangle(184, 150, 200, 160, fill=color, outline="")   # the bolt
        else:
            c.create_polygon(46, 36, 90, 56, 90, 264, 46, 284, fill="#6d4c41", outline="")
        c.create_text(115, 15, text="LOCKED" if self.locked else "UNLOCKED",
                      fill=color, font=("Segoe UI", 14, "bold"))
        if not self.connected:
            c.create_text(115, 160, text="OFFLINE", fill="#bdbdbd", font=("Segoe UI", 18, "bold"))

        stars = "*" * len(self.typed)
        if blocked:
            self.screen.config(text=f"BLOCKED {self.blocked_for}s", fg="#ff8a65")
        else:
            self.screen.config(text=stars or self.message[:16], fg="#80cbc4")
        lines = [f"Auto-lock: {self.auto_lock} s"]
        if not self.locked:
            lines.append(f"Locks again in {self.relock_in} s")
        lines.append(f"Wrong PINs: {self.wrong}/{MAX_TRIES}")
        self.info.config(text="\n".join(lines))


if __name__ == "__main__":
    run_device(SmartLock)
