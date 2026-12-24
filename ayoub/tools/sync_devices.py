"""sync_devices.py - copy the shared and team files into ayoub/all_devices.

    python tools/sync_devices.py          copy what changed
    python tools/sync_devices.py --check  only tell (exit code 1 if different)

all_devices/ needs its own copy of six device programs, so that one folder
can start everything. Edit the ORIGINAL file, then run this. A test
(tests/test_ui.py) fails if a copy was forgotten.
"""

import os
import shutil
import sys

AYOUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(AYOUB)
COPIES = {
    AYOUB: ("protocol.py", "device_base.py", "lock_device.py"),
    os.path.join(REPO, "Saad_Appliances"): ("appliance_ui.py", "ac_device.py", "vacuum_device.py", "washer_device.py"),
    os.path.join(REPO, "Ghita_Devices"): ("light_device.py", "purifier_device.py"),
}


def text(path):
    """File content without the Windows/Linux line ending difference."""
    with open(path, encoding="utf-8") as f:
        return f.read()


def different():
    """[(original, copy)] for every copy that is missing or old."""
    out = []
    for folder, names in COPIES.items():
        for name in names:
            original, copy = os.path.join(folder, name), os.path.join(AYOUB, "all_devices", name)
            if not os.path.exists(copy) or text(original) != text(copy):
                out.append((original, copy))
    return out


if __name__ == "__main__":
    changed = different()
    for original, copy in changed:
        print("different:" if "--check" in sys.argv else "copied:", os.path.relpath(copy, REPO))
        if "--check" not in sys.argv:
            shutil.copyfile(original, copy)
    if not changed:
        print("all copies are up to date")
    sys.exit(1 if changed and "--check" in sys.argv else 0)
