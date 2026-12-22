"""run_all.py - start the whole smart home with one command (for the demo).

    python run_all.py                    central app + lock + the real device
                                         windows of Saad and Ghita + the simulated
                                         extra devices (TV, CURTAIN, FRIDGE ...)
    python run_all.py --sim              simulate all devices except the lock
    python run_all.py --skip AC LIGHT    do not start AC and LIGHT here
                                         (because they run on another laptop)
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
TEAM = {   # device id: the teammate's real program
    "LIGHT": os.path.join(HERE, "..", "Ghita_Devices", "light_device.py"),
    "PURIFIER": os.path.join(HERE, "..", "Ghita_Devices", "purifier_device.py"),
    "AC": os.path.join(HERE, "..", "Saad_Appliances", "ac_device.py"),
    "VACUUM": os.path.join(HERE, "..", "Saad_Appliances", "vacuum_device.py"),
    "WASHER": os.path.join(HERE, "..", "Saad_Appliances", "washer_device.py"),
}


def start(script, *args):
    path = os.path.abspath(os.path.join(HERE, script))
    print("starting:", os.path.basename(path), *args, flush=True)
    # PYTHONPATH: the teammates' folders import protocol.py and device_base.py from here
    env = dict(os.environ, PYTHONPATH=HERE)
    return subprocess.Popen([sys.executable, path, *args], cwd=os.path.dirname(path), env=env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip", nargs="*", default=[], help="devices NOT to start here")
    ap.add_argument("--sim", action="store_true", help="simulate the teammates' devices")
    ap.add_argument("--no-central", action="store_true")
    ap.add_argument("--no-lock", action="store_true")
    args = ap.parse_args()
    skip = {s.upper() for s in args.skip}

    procs = []
    if not args.no_central:
        procs.append(start("central_app.py"))
        time.sleep(1.5)                    # let the server open port 5000 first
    if not args.no_lock and "LOCK" not in skip:
        procs.append(start("lock_device.py"))
    real = [] if args.sim else [d for d, path in TEAM.items() if os.path.exists(path)]
    for device in real:
        if device not in skip:
            procs.append(start(TEAM[device]))
    not_simulated = sorted(skip.union(real) - {"LOCK"})
    procs.append(start("sim_devices.py", *(["--skip", *not_simulated] if not_simulated else [])))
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
