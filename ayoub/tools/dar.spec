# dar.spec - the recipe for PyInstaller (run it with build_exe.py).
# One folder: several .exe files that share the same _internal folder.
import os
import sys

AYOUB = os.path.dirname(SPECPATH)
sys.path.insert(0, AYOUB)
from dar_app import DEVICES

LOGO = os.path.join(AYOUB, "smart_ui", "logo")
programs = {"DAR": "dar", "DAR Central only": "dar", "DAR Devices only": "dar"}
programs.update({f"Device - {d}": d.lower() for d in DEVICES})

a = Analysis(
    [os.path.join(AYOUB, "dar_app.py")],
    pathex=[AYOUB, os.path.join(AYOUB, "..", "Saad_Appliances"), os.path.join(AYOUB, "..", "Ghita_Devices"),
            os.path.join(AYOUB, "all_devices")],
    datas=[(os.path.join(AYOUB, "smart_ui", "assets"), "smart_ui/assets"),
           (os.path.join(AYOUB, "shared"), "shared"),
           (os.path.join(AYOUB, "scenarios.json"), "."), (os.path.join(AYOUB, "rules.json"), ".")],
    hiddenimports=["central_app", *(module for module, _ in DEVICES.values())],
    excludes=["numpy", "PIL", "smart_ui.bake", "unittest", "pydoc"],
)
pyz = PYZ(a.pure)
exes = [EXE(pyz, a.scripts, [], exclude_binaries=True, name=name, console=False, upx=False,
            icon=os.path.join(LOGO, icon + ".ico")) for name, icon in programs.items()]
COLLECT(*exes, a.binaries, a.datas, name="DAR", upx=False)
