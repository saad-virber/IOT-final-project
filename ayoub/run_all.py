"""run_all.py - start the whole smart home with one command (for the demo).

    python run_all.py                    central app + lock + all simulated devices
    python run_all.py --skip AC LIGHT    do not simulate AC and LIGHT
                                         (because Saad / Ghita run their real ones)
    python run_all.py --no-central       only the devices (central runs elsewhere)

Each program runs in its own process, exactly like on presentation day
when they run on different laptops. Ctrl+C (or closing the central
window) stops everything.
"""

import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def start(script, *args):
    cmd = [sys.executable, os.path.join(HERE, script), *args]
    print("starting:", " ".join(cmd[1:]), flush=True)
    return subprocess.Popen(cmd, cwd=HERE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip", nargs="*", default=[], help="simulated devices NOT to start")
    ap.add_argument("--no-central", action="store_true")
    ap.add_argument("--no-lock", action="store_true")
    args = ap.parse_args()

    procs = []
    if not args.no_central:
        procs.append(start("central_app.py"))
        time.sleep(1.5)                    # let the server open port 5000 first
    if not args.no_lock:
        procs.append(start("lock_device.py"))
    sims = ["sim_devices.py"] + (["--skip", *args.skip] if args.skip else [])
    procs.append(start(*sims))
    try:
        # stop when the central window is closed (or Ctrl+C)
        while all(p.poll() is None for p in procs[:1]):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    for p in procs:
        if p.poll() is None:
            p.terminate()


if __name__ == "__main__":
    main()
