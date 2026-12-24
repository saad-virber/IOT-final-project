"""start_all.py - open the eleven device windows with one command.

    python start_all.py 192.168.1.20              central app on another PC
    python start_all.py                           find the central app by itself
    python start_all.py 192.168.1.20 --only AC WASHER
    python start_all.py 192.168.1.20 --skip LOCK  (LOCK runs on another PC)

It does NOT start a central app: only one may run on the network.
Each device runs in its own process. Close the windows, or press Ctrl+C
here, to stop them.
"""

import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(HERE))          # smart_ui is in the ayoub folder
DEVICES = {
    "LOCK": "lock_device.py",
    "AC": "ac_device.py",
    "VACUUM": "vacuum_device.py",
    "WASHER": "washer_device.py",
    "PURIFIER": "purifier_device.py",
    "TV": "tv_device.py",
    "FRIDGE": "fridge_device.py",
    "SPRINKLER": "sprinkler_device.py",
    "CURTAIN": "curtain_device.py",
    "DOORBELL": "doorbell_device.py",
    "LIGHT": "light_device.py",   # last: the widest window, with free space beside it
}


def main():
    ap = argparse.ArgumentParser(description="Open the smart home devices")
    ap.add_argument("host", nargs="?", help="IP of the PC that runs the central app")
    ap.add_argument("--only", nargs="+", type=str.upper, choices=DEVICES, default=list(DEVICES))
    ap.add_argument("--skip", nargs="+", type=str.upper, choices=DEVICES, default=[])
    ap.add_argument("--headless", action="store_true", help="no windows (tests)")
    args = ap.parse_args()

    options = ["--host", args.host] if args.host else []
    if args.headless:
        options.append("--headless")
    procs = []
    wanted = [d for d in args.only if d not in args.skip]
    places = [None] * len(wanted)
    if not args.headless:
        from smart_ui.layout import window_places
        places = window_places(len(wanted))
    for device, place in zip(wanted, places):
        print("starting:", device, flush=True)
        at = ["--at", "{},{}".format(*place)] if place else []
        procs.append(subprocess.Popen(
            [sys.executable, os.path.join(HERE, DEVICES[device]), *options, *at], cwd=HERE))
    try:
        while any(p.poll() is None for p in procs):    # until every window is closed
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()


if __name__ == "__main__":
    main()
