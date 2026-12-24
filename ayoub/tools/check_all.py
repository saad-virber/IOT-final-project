"""check_all.py - the big test: the eleven REAL device windows, every command,
every scenario, the rules, and a restart of the central app.

    python tools/check_all.py             opens the windows (about 2 minutes)
    python tools/check_all.py --headless  the same without windows

Close the central app and all devices first. It prints OK or FAILED for each
line, and at the end the number of failures.
"""

import itertools
import os
import subprocess
import sys
import threading
import time

AYOUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AYOUB)

import protocol as P  # noqa: E402
from central_core import CentralCore  # noqa: E402

failures = []
printing = threading.Lock()


def check(name, good, detail=""):
    with printing:
        print(f"{'OK    ' if good else 'FAILED'} {name}  {detail}", flush=True)
        if not good:
            failures.append(name)


def ask(core, body):
    """Send one command and wait for the answer of the device."""
    done, box = threading.Event(), []
    core.send_body(body, callback=lambda r: (box.append(r), done.set()))
    done.wait(6)
    return box[0] if box else None


def wait_for(test, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return True
        time.sleep(0.1)
    return False


def values(param):
    """Good values of one parameter: all the choices, or smallest / middle / biggest."""
    if "options" in param:
        return param["options"]
    if "min" in param and "max" in param:
        return [param["min"], (param["min"] + param["max"]) // 2, param["max"]]
    return [param.get("default", "")]


def test_device(core, device, entry):
    """Every command with every kind of value, then two wrong ones."""
    good = busy = 0
    for command in entry["commands"]:
        cmd = command["cmd"]
        if cmd == "KEYPAD":
            continue                                 # the PIN is tested with the rules
        for combo in itertools.product(*(values(p) for p in command.get("params", []))):
            body = ":".join([device, cmd] + ([",".join(map(str, combo))] if combo else []))
            r = ask(core, body)
            if r and r.ok:
                good += 1
                shown = P.kv_decode(r.detail) if hasattr(P, "kv_decode") else {}
                if cmd.startswith("SET_") and shown and str(combo[-1]) not in map(str, shown.values()) and device != "CURTAIN":
                    check(body, False, f"the state does not show it: {r.detail}")
            elif r and r.code == "E_STATE":
                busy += 1                            # a correct "not now", e.g. PAUSE when it is not running
            else:
                check(body, False, str(r))
        for p in command.get("params", [])[-1:]:
            if "max" in p:
                before = [str(values(q)[0]) for q in command["params"][:-1]]
                r = ask(core, f"{device}:{cmd}:{','.join(before + [str(p['max'] + 1)])}")
                check(f"{device}:{cmd} refuses {p['max'] + 1}", bool(r) and r.code == "E_RANGE", str(r)[:70])
    r = ask(core, f"{device}:DANCE")
    check(f"{device} refuses an unknown command", bool(r) and r.code == "E_UNKNOWN_CMD", str(r)[:60])
    check(f"{device} all commands answered", good > 0, f"{good} done, {busy} refused with E_STATE")


def open_devices(headless):
    sys.path.append(os.path.join(AYOUB, "all_devices"))
    from start_all import DEVICES, HERE
    if headless:
        options = [["--headless"]] * len(DEVICES)
    else:
        from smart_ui.layout import window_places
        options = [["--at", f"{x},{y}"] for x, y in window_places(len(DEVICES))]
    return [subprocess.Popen([sys.executable, os.path.join(HERE, program), "--host", "127.0.0.1", *more],
                             cwd=HERE, stdout=subprocess.DEVNULL) for program, more in zip(DEVICES.values(), options)]


def opened(core):
    try:
        core.start()
        return True
    except OSError:
        return False


def main():
    fired, ended = [], {}

    def notify(kind, data):
        if kind == "rules" and isinstance(data, dict):
            fired.append(data["name"])
        elif kind == "scenario" and not data[3] and data[4] != "STARTED":
            ended[data[0]] = data[4]

    core = CentralCore(notify=notify)
    core.start()
    everyone = set(core.catalog)
    devices = open_devices("--headless" in sys.argv)
    try:
        check("all the devices connect", wait_for(lambda: set(core.snapshot()[0]) == everyone, 30), f"{len(core.snapshot()[0])} online")
        time.sleep(2)

        print("\n--- every command of every device")
        workers = [threading.Thread(target=test_device, args=(core, d, e)) for d, e in core.catalog.items()]
        for w in workers:
            w.start()
        for w in workers:
            w.join()

        print("\n--- rules (Bad air needs the Smoke! button of the purifier window)")
        fired.clear()
        for body in ("WASHER:STOP", "WASHER:START:QUICK", "FRIDGE:CLOSE_DOOR", "FRIDGE:OPEN_DOOR", "DOORBELL:RING", "LOCK:LOCK",
                     "LOCK:KEYPAD:1234", "LOCK:LOCK", "LOCK:KEYPAD:0000", "LOCK:KEYPAD:0000", "LOCK:KEYPAD:0000"):
            ask(core, body)
        for rule in core.rules:
            if "Bad air" not in rule["name"]:
                check(f"rule {rule['name']}", wait_for(lambda name=rule["name"]: name in fired, 40))
        ask(core, "FRIDGE:CLOSE_DOOR")

        print("\n--- scenarios")
        for name in core.scenarios:
            core.run_scenario(name)
            wait_for(lambda n=name: n in ended, 40)
            check(f"scenario {name}", ended.get(name, "").startswith("DONE"), ended.get(name, "no end"))

        print("\n--- the central app stops and starts again")
        core.stop()
        time.sleep(2)
        core = CentralCore(notify=notify)
        wait_for(lambda: opened(core), 15)           # the system may need a moment to free the port
        check("all the devices come back", wait_for(lambda: set(core.snapshot()[0]) == everyone, 30), f"{len(core.snapshot()[0])} online")
    finally:
        core.stop()
        for p in devices:
            p.terminate()
    print(f"\n{len(failures)} failures", *failures, sep="\n  ")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
