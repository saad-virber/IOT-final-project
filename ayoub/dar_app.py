"""dar_app.py - the program inside the .exe files (made by tools/build_exe.py).

All the .exe files contain this same program. It looks at its own name:

    DAR.exe                   central app + the eleven device windows (one laptop)
    DAR Central only.exe      central app, the devices run on other laptops
    DAR Devices only.exe      the eleven devices, the central app runs on another laptop
    Device - AC.exe, ...      one device

Without the .exe:  python dar_app.py --role home | central | devices | AC | LOCK ...

A device finds the central app by itself. If the Wi-Fi blocks that, write the
address of the central laptop in the file central_ip.txt, beside the .exe files.
"""

import importlib
import os
import socket
import subprocess
import sys
import time

FROZEN = getattr(sys, "frozen", False)               # True inside the .exe
FOLDER = os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
DEVICES = {     # role: (module, class). LIGHT is last: the widest window, with free space beside it
    "LOCK": ("lock_device", "SmartLock"), "PURIFIER": ("purifier_device", "AirPurifier"),
    "AC": ("ac_device", "AirConditioner"), "VACUUM": ("vacuum_device", "RobotVacuum"),
    "WASHER": ("washer_device", "WashingMachine"), "TV": ("tv_device", "SmartTV"),
    "CURTAIN": ("curtain_device", "SmartCurtain"), "FRIDGE": ("fridge_device", "SmartFridge"),
    "DOORBELL": ("doorbell_device", "DoorbellCamera"), "SPRINKLER": ("sprinkler_device", "GardenSprinkler"),
    "LIGHT": ("light_device", "SmartLighting"),
}
if not FROZEN:                                       # the .exe has all the modules inside
    for name in ("Saad_Appliances", "Ghita_Devices"):
        sys.path.append(os.path.join(FOLDER, "..", name))
    sys.path.append(os.path.join(FOLDER, "all_devices"))


def my_role():
    """From --role X, or from the name of the .exe."""
    if "--role" in sys.argv:
        i = sys.argv.index("--role")
        role = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        return role
    name = os.path.splitext(os.path.basename(sys.executable))[0].lower() if FROZEN else ""
    if name.startswith("device - "):
        return name[len("device - "):].upper()
    return "central" if "central" in name else "devices" if "devices" in name else "home"


def start(role, *args):
    """Run this same program again, in its own process, with another role."""
    me = [sys.executable] if FROZEN else [sys.executable, os.path.abspath(__file__)]
    return subprocess.Popen([*me, "--role", role, *args])


def central_ip():
    """The address in central_ip.txt, or None (then the device searches)."""
    try:
        with open(os.path.join(FOLDER, "central_ip.txt"), encoding="utf-8-sig") as f:
            lines = [line.strip() for line in f]
    except OSError:
        return None
    return next((line for line in lines if line and not line.startswith("#")), None)


def start_devices(host):
    from smart_ui.layout import window_places
    options = ["--host", host] if host else []
    return [start(device, *options, "--at", "{},{}".format(*place))
            for device, place in zip(DEVICES, window_places(len(DEVICES)))]


def central_is_running():
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", 5000)) == 0


def message(text):
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    messagebox.showinfo("DAR", text, parent=root)
    root.destroy()


def home():
    if central_is_running():
        message("DAR is already open on this computer. Only one central app may run.")
        return
    central = start("central", "--front")
    while central.poll() is None and not central_is_running():
        time.sleep(0.2)                              # the server must open port 5000 first
    devices = start_devices("127.0.0.1") if central.poll() is None else []
    central.wait()                                   # until the central window is closed
    for p in devices:
        if p.poll() is None:
            p.terminate()


def main():
    role = my_role()
    if role == "home":
        home()
    elif role == "central":
        import central_app
        central_app.main()
    elif role == "devices":
        for p in start_devices(central_ip()):
            p.wait()
    elif role in DEVICES:
        ip = central_ip()
        if ip and "--host" not in sys.argv:
            sys.argv += ["--host", ip]
        module, name = DEVICES[role]
        from device_base import run_device
        run_device(getattr(importlib.import_module(module), name))
    else:
        message(f"Unknown role: {role}. The devices are: {', '.join(DEVICES)}")


if __name__ == "__main__":
    main()
