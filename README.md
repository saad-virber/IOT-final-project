# Smart Home IoT Simulation

<img src="ayoub/smart_ui/logo/dar_icon.png" width="120" alt="DAR logo">

One central control app and eleven smart devices. They talk over TCP with one
text protocol: `KIND|ID|DEVICE:COMMAND:PARAMS`.

| Folder | Owner | Content |
|---|---|---|
| `ayoub/` | Ayoub | Protocol, central app, shared device base, door lock, window design (`smart_ui/`), tests, protocol PDF |
| `ayoub/all_devices/` | everyone | All eleven devices in one folder, and `start_all.py` |
| `Ghita_Devices/` | Ghita | Smart lighting, air purifier |
| `Saad_Appliances/` | Saad | Air conditioner, robot vacuum, washing machine, integration report |

## Run it without Python (.exe)

`python tools/build_exe.py` in `ayoub/` makes the folder `ayoub/dist/DAR` (needs
`python -m pip install pyinstaller` once). Then double-click:

- `DAR.exe`: the central app and the eleven devices on one laptop
- `DAR Central only.exe` and `DAR Devices only.exe`: for two laptops
- `Device - AC.exe` and ten more: one device each

`ayoub/dist/DAR.zip` is the same folder, to copy to another Windows laptop. Its
`READ ME.txt` explains the use with several laptops. The `.exe` files are not in
this repository: build them again after changing the code.

## Run everything

You need Python 3.9 or newer on Windows. No extra library is needed.

```powershell
cd ayoub
python run_all.py
```

This opens the central app and the eleven device windows. Close the central
window to stop everything. `python run_all.py --sim` opens only the central app
and the lock, and simulates the other devices without a window.

On two laptops: `python central_app.py` in `ayoub/` on the first one, then
`python start_all.py <IP of the first laptop>` in `ayoub/all_devices/` on the
second one. Start each device only once, and only one central app.

![The central app](ayoub/docs/screenshots/central_control.jpg)

People live in the house and react to the scenarios (guests for PARTY, bed for
GOOD_NIGHT ...): [ayoub/docs/PEOPLE.md](ayoub/docs/PEOPLE.md).

How the interface is built, what changed and what is not tested yet:
[ayoub/docs/UI_REDESIGN.md](ayoub/docs/UI_REDESIGN.md).

To run one device alone (for example on another laptop on the same network):

```powershell
cd Saad_Appliances
$env:PYTHONPATH = "..\ayoub"
python ac_device.py
```

The device finds the central app by itself. If it does not, add
`--host <IP of the central laptop>`.

## Run the tests

The big test opens the eleven windows and tries everything (about one minute, close
the other programs first): `python tools/check_all.py` in `ayoub/`.

The window tests (`tests/test_ui.py`) open small windows for a few seconds.

```powershell
cd ayoub
python -m unittest discover tests
$env:PYTHONPATH = "..\ayoub"
cd ..\Ghita_Devices
python -m unittest test_ghita_devices
cd ..\Saad_Appliances
python -m unittest test_appliances
```
