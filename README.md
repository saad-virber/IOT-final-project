# Smart Home IoT Simulation

One central control app and six smart devices. They talk over TCP with one
text protocol: `KIND|ID|DEVICE:COMMAND:PARAMS`.

| Folder | Owner | Content |
|---|---|---|
| `ayoub/` | Ayoub | Protocol, central app, shared device base, door lock, tests, protocol PDF |
| `Ghita_Devices/` | Ghita | Smart lighting, air purifier |
| `Saad_Appliances/` | Saad | Air conditioner, robot vacuum, washing machine, integration report |

## Run everything

You need Python 3.9 or newer on Windows. No extra library is needed.

```powershell
cd ayoub
python run_all.py
```

This opens the central app and the six device windows. TV, curtain, fridge,
doorbell and sprinkler are simulated without a window. Close the central
window to stop everything.

To run one device alone (for example on another laptop on the same network):

```powershell
cd Saad_Appliances
$env:PYTHONPATH = "..\ayoub"
python ac_device.py
```

The device finds the central app by itself. If it does not, add
`--host <IP of the central laptop>`.

## Run the tests

```powershell
cd ayoub
python -m unittest discover tests
$env:PYTHONPATH = "..\ayoub"
cd ..\Ghita_Devices
python -m unittest test_ghita_devices
cd ..\Saad_Appliances
python -m unittest test_appliances
```
