"""device_base.py - everything a smart device needs, written ONCE.

Every device (AC, LIGHT, LOCK, VACUUM ...) is a TCP *client* of the central
app. The network part is the same for all of them, so it lives here. A team
member who writes a device only writes the device logic and its drawing:

    class AC(DeviceApp):
        DEVICE_ID = "AC"
        def state(self):            -> dict of the current state
        def handle(self, cmd, p):   -> do the command (raise DeviceError if not)
        def tick(self):             -> called every second (simulation)
        def build_ui(self, frame):  -> create the Tkinter widgets (optional)
        def refresh_ui(self):       -> redraw from the state (optional)

    if __name__ == "__main__":
        run_device(AC)

How the pieces fit (the same pattern as the chat homework):

    [network thread]  recv() blocks, so it runs in its own thread.
          |           It cuts the stream into lines (LineBuffer), answers
          |           PING by itself, and puts every other line in a Queue.
          v
    [queue.Queue]     thread-safe "mailbox" between the 2 threads
          |
          v
    [Tk main thread]  root.after(100) empties the queue, runs handle(),
                      sends ACK/ERR and redraws. Tkinter is NOT thread-safe,
                      so ONLY this thread touches widgets.

    [backup thread]   while somebody holds the window's title bar, Windows
                      stops the Tk loop. This thread notices it and empties
                      the queue instead (logic and ACK only, no widgets), so
                      the device still answers. The window redraws after.

The look of the window (colors, buttons, pictures) is in the smart_ui folder.

Extra features: UDP discovery (finds the central app on the LAN by itself),
auto-reconnect every 2 s, heartbeat PING/PONG, 15 s silence detection.
"""

import argparse
import os
import queue
import socket
import sys
import threading
import time

import protocol as P
from protocol import DeviceError

# smart_ui (colors, buttons, pictures) is beside this file, or one folder up
# when this file is the copy in all_devices.
HERE = os.path.dirname(os.path.abspath(__file__))
UI_HOME = HERE if os.path.isdir(os.path.join(HERE, "smart_ui")) else os.path.dirname(HERE)
if UI_HOME not in sys.path:
    sys.path.append(UI_HOME)


# =================================================================
#  1. UDP discovery: "is there a central app on this network?"
# =================================================================

def discover_central(name, timeout=1.0):
    """Broadcast a UDP question, return (host, tcp_port) or None.

    Question : HELLO|0|<NAME>:DISCOVER:v1   (to port 5001, broadcast)
    Answer   : ACK|0|SYS:CENTRAL:port=5000  (from the central app)
    The central app's IP is simply the address the answer came from.
    """
    question = P.encode(P.build("HELLO", 0, name, "DISCOVER", P.VERSION))
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        udp.settimeout(timeout)
        # broadcast for other laptops + localhost for the same laptop
        for target in ("255.255.255.255", "127.0.0.1"):
            try:
                udp.sendto(question, (target, P.DISCOVERY_PORT))
            except OSError:
                pass  # no network card for broadcast: fine, try the next
        data, (ip, _) = udp.recvfrom(1024)
        msg = P.parse(data.decode(P.ENCODING))
        if msg.kind == "ACK" and msg.command == "CENTRAL":
            port = int(P.kv_decode(msg.params).get("port", P.TCP_PORT))
            return ip, port
    except (OSError, ValueError):
        pass  # timeout or garbage: no central app answered
    finally:
        udp.close()
    return None


# =================================================================
#  2. The connection (network thread)
# =================================================================

class Connection:
    """Keeps ONE TCP connection to the central app alive, forever.

    Puts these items in `inbox` for the main thread:
        ("status", "connected", "127.0.0.1:5000")
        ("status", "disconnected", reason)
        ("msg", Message, time)      every line except PING/PONG, and when it arrived
    """

    def __init__(self, name, inbox, host=None, port=P.TCP_PORT):
        self.name = name
        self.inbox = inbox
        self.fixed_host = host       # None = use UDP discovery
        self.port = port
        self.sock = None
        self.send_lock = threading.Lock()   # two threads may send at once
        self.running = False

    def start(self):
        self.running = True
        threading.Thread(target=self._run, daemon=True, name=f"net-{self.name}").start()

    def stop(self):
        self.running = False
        self._close()

    def send(self, line):
        """Send one line. Safe to call from any thread. False if offline."""
        sock = self.sock
        if sock is None:
            return False
        try:
            with self.send_lock:
                sock.sendall(P.encode(line))
            return True
        except OSError:
            self._close()     # the reader thread will notice and reconnect
            return False

    # ------------------------------------------------------------------
    def _run(self):
        """Connect -> read until it breaks -> wait 2 s -> connect again."""
        while self.running:
            reason = "stopped"
            try:
                host, port = self._find_server()
                sock = socket.create_connection((host, port), timeout=3)
                sock.settimeout(1.0)   # recv() wakes up every second
                self.sock = sock
                self.send(P.build("HELLO", 0, self.name, "REGISTER", P.VERSION))
                self.inbox.put(("status", "connected", f"{host}:{port}"))
                reason = self._read_loop(sock)
            except OSError as e:
                reason = f"cannot connect ({e.strerror or e})"
            self._close()
            if self.running:
                self.inbox.put(("status", "disconnected", reason))
                time.sleep(P.RECONNECT_EVERY)    # auto-reconnect

    def _find_server(self):
        if self.fixed_host:
            return self.fixed_host, self.port
        found = discover_central(self.name)
        return found if found else ("127.0.0.1", self.port)

    def _read_loop(self, sock):
        buf = P.LineBuffer()
        last_heard = last_ping = time.time()
        while self.running:
            try:
                chunk = sock.recv(4096)
                if not chunk:
                    return "server closed the connection"
                last_heard = time.time()
                for line in buf.feed(chunk):
                    self._on_line(line)
            except socket.timeout:
                pass                       # nothing arrived this second
            except OSError as e:
                return f"connection lost ({e})"
            now = time.time()
            if now - last_ping >= P.PING_EVERY:          # heartbeat
                self.send(P.build("PING", 0, "SYS", "PING"))
                last_ping = now
            if now - last_heard > P.SILENCE_LIMIT:       # dead server
                return "no answer for 15 s"
        return "stopped"

    def _on_line(self, line):
        try:
            msg = P.parse(line)
        except P.ProtocolError as e:
            self.send(P.build("ERR", 0, self.name, "E_FORMAT", str(e)))
            return
        if msg.kind == "PING":            # answered here, no need for the UI
            self.send(P.build("PONG", 0, "SYS", "PONG"))
        elif msg.kind != "PONG":
            self.inbox.put(("msg", msg, time.monotonic()))

    def _close(self):
        sock, self.sock = self.sock, None
        if sock:
            try:
                sock.close()
            except OSError:
                pass


# =================================================================
#  3. The device (logic + optional Tkinter window)
# =================================================================

class DeviceApp:
    """Base class of every device. Subclasses fill in the 5 methods."""

    DEVICE_ID = "DEVICE"      # must match the catalog (AC, LIGHT, LOCK ...)
    TITLE = "Smart device"
    TICK = 1.0                # seconds between two tick() calls
    WINDOW = (464, 540)       # size this window needs, in design units

    def __init__(self, host=None, port=P.TCP_PORT, headless=False):
        self.inbox = queue.Queue()
        self.conn = Connection(self.DEVICE_ID, self.inbox, host, port)
        self.headless = headless
        self.connected = False
        self._events = []           # filled by emit(), sent after the ACK
        self._last_sent = None      # last state sent, to detect changes
        self._next_tick = time.time() + self.TICK
        self.root = None
        self.win = None             # the DeviceWindow (smart_ui)
        self.window_at = None       # "+X+Y": where start_all.py wants the window
        self._ui_ready = False      # True once the window is built
        self.log_lines = []         # last messages (shown in the window)
        self._logic_lock = threading.RLock()  # one thread at a time runs the logic
        self._ui_thread = None           # the Tk main thread (window mode only)
        self._ui_late = False            # the backup thread worked: redraw later
        self._unshown = []               # log lines not yet in the window
        self._untold = None              # feedback not yet in the window
        self._last_pump = time.time()    # when the Tk loop last ran
        self._heard = time.monotonic()   # when the message we handle now arrived
        self.people = None               # who is at home (smart_ui/people.py), only for the drawing

    # ---------- to override in each device --------------------------------
    def state(self):
        """Return the current state as a dict, e.g. {"power": "ON"}."""
        return {}

    def handle(self, cmd, params):
        """Execute a command. Raise DeviceError("E_...", "why") on failure."""
        if cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"{self.DEVICE_ID} has no command {cmd}")

    def tick(self):
        """Called every second: move the simulation forward."""

    def build_ui(self, frame):
        """Create the widgets inside `frame`. Default: a list of the state."""
        self._labels = {}
        for key in self.state():
            row = _state_row(frame, key)
            self._labels[key] = row

    def refresh_ui(self):
        """Redraw from self.state(). Called after every change."""
        for key, value in self.state().items():
            if key in getattr(self, "_labels", {}):
                self._labels[key].config(text=str(value))

    def draw_people(self, looks):
        """Draw the people of the house in this window: {name: Look}, 20 times
        per second while somebody is at home. Default: only the line of text."""

    # ---------- helpers for subclasses -------------------------------------
    def emit(self, event, params=""):
        """Report something that happened, e.g. emit("DONE", "program=QUICK").

        Sent as EVT|0|DEVICE:EVENT:PARAMS right after the ACK (or at once
        if it happened during tick()).
        """
        self._events.append((event, str(params)))

    def local_action(self, cmd, params=""):
        """A button ON the device was pressed (not a command from the app).

        Runs the same handle() code, then tells the central app the new
        state with an EVT, because there is no CMD to answer.
        Returns None if OK, or the DeviceError.
        """
        error = None
        with self._logic_lock:
            try:
                self.handle(cmd, params)
            except DeviceError as e:
                error = e
                self.log(f"local {cmd}: {e.code} {e.detail}")
            self._tell("This window", cmd, params, error)
            self._flush()
        return error

    def _tell(self, who, cmd, params, error):
        """Show under the controls what the last command did, or why not."""
        what = f"{cmd} {params}".strip() if cmd != "KEYPAD" else "KEYPAD ****"    # never show a PIN
        feedback = (f"{who}: {what}" + (f"  {error.code}, {error.detail}" if error else ""), error is None)
        if self._can_draw():
            self.win.feedback(*feedback)
        else:
            self._untold = feedback

    def log(self, text):
        line = f"{time.strftime('%H:%M:%S')}  {text}"
        self.log_lines = (self.log_lines + [line])[-200:]
        if self.headless:
            print(f"[{self.DEVICE_ID}] {line}", flush=True)
        elif self._can_draw():
            self.win.add_log(line)
        elif self._ui_ready:
            self._unshown.append(line)      # shown when the Tk loop is back

    def _can_draw(self):
        """True only when the window exists AND we are in the Tk thread."""
        return self._ui_ready and threading.current_thread() is self._ui_thread

    # ---------- the engine (do not override) --------------------------------
    def send(self, line):
        if self.conn.send(line) and not line.startswith(("PING", "PONG")):
            self.log(f"OUT {line}")

    def pump(self):
        """Empty the inbox and run the timer. Called every 100 ms."""
        with self._logic_lock:
            self._pump()

    def _pump(self):
        while True:
            try:
                item = self.inbox.get_nowait()
            except queue.Empty:
                break
            if item[0] == "status":
                self.connected = item[1] == "connected"
                self.log(f"--- {item[1]} {item[2]}")
                self._last_sent = None       # resend full state on reconnect
                self._show_status()
            else:
                self._heard = item[2]        # the window may be late: keep the real time
                self._on_message(item[1])
        if time.time() >= self._next_tick:
            self._next_tick += self.TICK
            self.tick()
            self._flush()

    def _on_message(self, msg):
        self.log(f"IN  {P.build(*msg)}")
        if msg.kind == "ACK" and msg.command == "OK" and msg.params == "registered":
            self._flush(force=True)          # registered: send our full state
        elif msg.kind == "CMD":
            if msg.device != self.DEVICE_ID:
                self.send(P.build("ERR", msg.id, msg.device, "E_UNKNOWN_DEVICE",
                                  f"I am {self.DEVICE_ID}"))
                return
            try:
                self.handle(msg.command, msg.params)
            except DeviceError as e:
                self.send(P.build("ERR", msg.id, self.DEVICE_ID, e.code, e.detail))
                self._tell("Central app", msg.command, msg.params, e)
            else:
                # the ACK carries the full new state (no extra STATE needed)
                state_text = P.kv_encode(self.state())
                self.send(P.build("ACK", msg.id, self.DEVICE_ID, "OK", state_text))
                self._last_sent = state_text
                self._tell("Central app", msg.command, msg.params, None)
            self._flush()
        elif msg.kind == "EVT" and msg.device == "SYS" and msg.command == "PEOPLE" and not self.headless:
            self._follow_people(P.kv_decode(msg.params))
        # other ACK/ERR/EVT from the server need no action in a device

    # ---------- the people of the house (only a picture, no device logic) ----
    def _follow_people(self, values):
        """The central app told us the scene. An older smart_ui has no people."""
        try:
            from smart_ui.people import People
            self.people = self.people or People(time.monotonic())
            self.people.follow(values["scene"], values["before"], float(values["lasted"]),
                               float(values["age"]), self._heard)
        except (ImportError, KeyError, ValueError) as e:
            self.log(f"--- people not shown: {e!r}")
            return
        self._show_people()

    def _show_people(self):
        if self.people and self._can_draw():
            self.win.clock.play("people", self._people_frame)

    def _people_frame(self, dt):
        """One picture of the people. Stops when the house is empty and quiet."""
        from smart_ui.people import WATCHES, sentence
        now = time.monotonic()
        looks = self.people.everybody(now)
        self.win.show_people(sentence(self.people, WATCHES.get(self.DEVICE_ID, "HOUSE"), now))
        self.draw_people(looks)
        return bool(looks) or now - self.people.since < 20

    def _flush(self, force=False):
        """Send the queued events, and the state if it changed."""
        state_text = P.kv_encode(self.state())
        if force or state_text != self._last_sent:
            self.send(P.build("EVT", 0, self.DEVICE_ID, "STATE", state_text))
            self._last_sent = state_text
        for event, params in self._events:
            self.send(P.build("EVT", 0, self.DEVICE_ID, event, params))
        self._events = []
        if self._can_draw():
            self.refresh_ui()

    def _catch_up_ui(self):
        """Tk thread: show what the backup thread did while Tk was stopped."""
        with self._logic_lock:
            if not self._ui_late:
                return
            self._ui_late = False
            for line in self._unshown[-200:]:
                self.win.add_log(line)
            self._unshown = []
            if self._untold:
                self.win.feedback(*self._untold)
                self._untold = None
            self._show_status()
            self.refresh_ui()
            self._show_people()

    def _backup_loop(self):
        """Backup thread: run the logic when the Tk loop is stopped > 0.5 s."""
        while self.conn.running:
            time.sleep(0.1)
            if time.time() - self._last_pump > 0.5:
                with self._logic_lock:
                    self._ui_late = True
                    self._pump()

    # ---------- running ----------------------------------------------------
    def run(self):
        self.conn.start()
        if self.headless:
            try:
                while True:
                    self.pump()
                    time.sleep(0.1)
            except KeyboardInterrupt:
                self.conn.stop()
        else:
            self._run_window()

    def _open_window(self):
        """Create the window (kept apart from the loop, so tests can use it)."""
        import tkinter as tk
        try:
            from smart_ui import theme
            from smart_ui.device_window import DeviceWindow
        except ImportError as e:
            raise SystemExit(f"{e}: the smart_ui folder is missing. Keep the project folders "
                             "together (clone the whole repository).") from None

        theme.sharp_text()
        theme.taskbar_button(self.DEVICE_ID)
        self.root = tk.Tk()
        self.win = DeviceWindow(self.root, self.DEVICE_ID, self.TITLE, self.WINDOW, self.window_at)
        self.build_ui(self.win.body)
        for line in self.log_lines:
            self.win.add_log(line)
        self._ui_thread = threading.current_thread()
        self._ui_ready = True
        self.refresh_ui()
        self._show_status()
        self._show_people()

    def _run_window(self):
        self._open_window()

        def loop():                     # the after() polling loop
            self._last_pump = time.time()
            self._catch_up_ui()
            self.pump()
            self.root.after(100, loop)

        self.root.after(100, loop)
        self._last_pump = time.time()
        threading.Thread(target=self._backup_loop, daemon=True, name="backup").start()
        self.root.protocol("WM_DELETE_WINDOW", self._quit)
        self.root.mainloop()

    def _show_status(self):
        if self._can_draw():
            self.win.show_link(self.connected)

    def _quit(self):
        self.conn.stop()
        self.root.destroy()


def _state_row(frame, key):
    """One 'key: value' row for the default UI. Returns the value label."""
    from smart_ui import widgets as W
    value = W.label(W.line(frame, key), "-", 12, bold=True)
    value.pack(side="left")
    return value


def run_device(cls):
    """Command line for every device file:  python ac.py [--host IP] [--headless]"""
    ap = argparse.ArgumentParser(description=f"{cls.TITLE} ({cls.DEVICE_ID})")
    ap.add_argument("--host", help="IP of the central app (default: UDP discovery, then 127.0.0.1)")
    ap.add_argument("--port", type=int, default=P.TCP_PORT)
    ap.add_argument("--headless", action="store_true", help="no window (tests)")
    ap.add_argument("--at", metavar="X,Y", help="where to put the window on the screen")
    args = ap.parse_args()
    device = cls(args.host, args.port, args.headless)
    if args.at:
        device.window_at = "+{}+{}".format(*args.at.split(","))
    device.run()
