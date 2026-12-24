# All eleven devices in one folder

Open the eleven device windows on one PC while the central app runs on another PC
of the same network (PowerShell, from the repo folder):

```powershell
cd ayoub\all_devices
python start_all.py <IP of the central PC>
```

One device alone: `python ac_device.py --host <IP of the central PC>`

Only one central app may run on the network, and each device must run on only
one PC. Use `--skip LOCK AC` or `--only WASHER` to choose the devices.

The TV, fridge, sprinkler, curtain and doorbell programs exist only here.
Saad presents the TV, fridge and sprinkler; Ghita the curtain and doorbell.

The other six device programs here are copies of the files in `ayoub/`, `Saad_Appliances/`
and `Ghita_Devices/`, so no `PYTHONPATH` is needed. After changing a device in
its original folder, copy it here again with one command:

```powershell
cd ayoub
python tools\sync_devices.py
```

The windows use the design in `ayoub/smart_ui`, so keep the whole `ayoub` folder
on each PC (with `git pull`). Do not copy `all_devices` alone.
