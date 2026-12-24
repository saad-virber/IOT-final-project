"""build_exe.py - make the Windows programs (.exe) of the smart home.

    python -m pip install pyinstaller        once
    python tools/build_exe.py                in ayoub/

Result: ayoub/dist/DAR/ (open DAR.exe) and ayoub/dist/DAR.zip (for the other
laptops: they do not need Python). Run it again after changing the code. An
.exe only runs on the same kind of system it was made on.
"""

import os
import shutil
import subprocess
import sys

AYOUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(AYOUB, "dist")

NOTE = """DAR - smart home control

DAR.exe                 opens everything on this laptop: central app + 11 devices.
DAR Central only.exe    the central app. The devices run on other laptops.
DAR Devices only.exe    the 11 devices. The central app runs on another laptop.
Device - ....exe        one device.

Keep all the files together (the _internal folder too). Python is not needed.

SEVERAL LAPTOPS
1. All the laptops are on the same Wi-Fi, with no VPN.
2. Only ONE laptop opens the central app. When Windows asks, allow it on the network.
3. Open each device only once, on one laptop.
4. A device stays on "NO LINK, RETRYING"? Open central_ip.txt, write the address
   shown at the top of the central app, save, and open the device again.
"""


def main():
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                    "--distpath", DIST, "--workpath", os.path.join(AYOUB, "build"),
                    os.path.join(AYOUB, "tools", "dar.spec")], check=True)
    folder = os.path.join(DIST, "DAR")
    with open(os.path.join(folder, "READ ME.txt"), "w", encoding="utf-8") as f:
        f.write(NOTE)
    with open(os.path.join(folder, "central_ip.txt"), "w", encoding="utf-8") as f:
        f.write("# Only if a device does not find the central app: write its address on the next line\n")
    shutil.make_archive(os.path.join(DIST, "DAR"), "zip", DIST, "DAR")
    print("done:", folder)


if __name__ == "__main__":
    main()
