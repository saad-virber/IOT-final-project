# The new interface

The central app and the eleven device windows share one design, in
`ayoub/smart_ui`. It uses only Python and Tkinter: nothing to install.
The device IDs, commands, state keys, rules and exports are the same as before.
The protocol has one new message (the people, see [PEOPLE.md](PEOPLE.md)); a program
that does not know it can ignore it, so old and new versions can talk to each other.

![Central app](screenshots/central_control.jpg)
![Device windows](screenshots/all_device_windows.jpg)

## What the central app shows

- **House plan.** Every lamp, colour, curtain, vacuum trail or door you see comes
  from the last state sent by the device. Click a device or a lamp to select it.
  An offline device is grey and its label says "offline".
- **Control.** State of the selected device, its commands, and a box to type a
  raw command. The line above the box shows the real answer (OK or the error).
- **Scenarios.** Each step says waiting, sent, OK, the error code, or SKIPPED.
  A step says OK only after the ACK of the device has arrived.
- **Rules.** Trigger, condition, commands, ON/OFF, and the last time it fired
  with the results.
- **Activity.** All protocol messages with filters, search, and CSV/XML export.

Status is always written in words or with an icon, never only with a colour.

## How it works (to explain it)

| File in `smart_ui/` | Job |
|---|---|
| `theme.py` | Colours, fonts, screen scale (100, 125, 150 %), the name `BRAND = "DAR"` |
| `widgets.py` | Buttons, sliders, cards, console: used by every window |
| `images.py` | Loads the pictures and changes their light |
| `animate.py` | One timer per window; it stops when nothing moves |
| `device_window.py` | The common frame of the eleven device windows |
| `motion.py` | How things move: used by the device windows and by the house, so both show the same movement |
| `people.py`, `people_view.py` | The people in the house: who is where in each scenario, and drawing them. See [PEOPLE.md](PEOPLE.md) |
| `house_map.py`, `house.py` | Measurements of the plan, and drawing it from the device states |
| `panels.py` | The four tabs of the central app |
| `layout.py` | Where to put the device windows on the screen |
| `logo/` | The logo and the icons of the programs (drawn by `bake/art_logo.py`) |
| `bake/` | Draws the pictures. Only for developers, never needed to run |

**How a room lights up.** A picture is a list of colour numbers plus a small
colour table (palette). When a lamp changes, the program recalculates only the
colour table: base colour + light of the lamp x brightness. It does not touch
the pixels, so it takes about 20 ms for the whole house on the test machine.

**The same movement in two windows.** The vacuum reports only its status, its mode
and its progress (0 to 100 %). The device window and the central app both give
these to the same class, `VacuumMotion`: progress 40 % means the point at 40 % of
the route in `house_map.py`. So the robot is at the same place in both windows,
also on two laptops, without sending a position over the network. The other
devices share their speeds in the same file.

**Threads.** As before: the network threads never touch a window. They put
messages in a `queue.Queue`, and the window reads it with `after()`.

## Changed files

- New: `ayoub/smart_ui/`, `ayoub/tools/sync_devices.py`, `ayoub/tests/test_ui.py`,
  this page and `docs/screenshots/`.
- Rewritten windows: `ayoub/central_app.py`, `ayoub/lock_device.py`,
  `Saad_Appliances/{ac,vacuum,washer}_device.py`,
  `Ghita_Devices/{light,purifier}_device.py`,
  `ayoub/all_devices/{tv,curtain,fridge,doorbell,sprinkler}_device.py`.
  Only the window code changed, not the device logic.
- `Saad_Appliances/appliance_ui.py`: only the parameter helper is left.
- `ayoub/device_base.py`: opens the shared window and shows the result of each action.
- `ayoub/central_core.py`: remembers when a rule last fired and its results.
- `ayoub/run_all.py`: opens eleven real windows (five were simulated before).
- `ayoub/all_devices/`: copies updated; `start_all.py` places the windows.

To change a picture: edit `smart_ui/bake/art_*.py`, then run
`python -m smart_ui.bake.bake` in `ayoub/` (needs numpy, Pillow and Playwright).

## The logo

Two woven squares make the eight-point star of Moroccan tiles. In the middle, the
lit door of a house: "dar" means home. Cyan is the network, violet the scenarios,
amber the lamps: the same colours as in the app.

## The .exe files

`dar_app.py` is the program inside every `.exe`. It looks at its own file name to
know what to open. PyInstaller (`tools/dar.spec`) only packs Python, Tkinter and
our files together; the code is the same as with `python run_all.py`.

## Checks done (Dec 24, 2026, one machine: Linux with Python 3.12, and Windows with Python 3.14)

- Automatic tests: 75 in `ayoub/tests` (50 old, 25 new), 8 for Saad, 6 for Ghita: all pass.
- Eleven real windows with the central app: 11 of 11 online, on both systems.
- Exports, screen sizes and the Smoke! rule were checked on Linux only.
- HOME, LEAVE_HOME, MOVIE and GOOD_NIGHT run; GOOD_NIGHT stops when the lock is offline.
- Wrong commands show E_RANGE, E_UNKNOWN_DEVICE, E_FORMAT, E_AUTH.
- All six rules fire (Bad air with the Smoke! button). CSV and XML exports open.
- Central app stopped and started again: all devices came back by themselves.
- Central window at 1280x720, 1366x700, 1536x820 and 1920x1010, and scales 100, 125, 150 %.
- `python tools/check_all.py`: opens the eleven windows and tries every command with
  its smallest and biggest values, wrong values, five rules, the ten scenarios and a
  restart of the central app: 0 failures.

## Limits

- With a VPN or proxy running, check the address in the header with `ipconfig`
  before you give it to the others. Best: turn the VPN off for the demo.
- Not checked in this version: several laptops on one Wi-Fi, a one-hour run, the Godot house.
- On Windows the fonts are Segoe UI and Bahnschrift, so text looks a little
  different from the screenshots, which were made on Linux.
- Eleven windows overlap on one laptop screen, also when `layout.py` makes them smaller. For the demo, use a second laptop
  or `--only` / `--skip`.
- A PIN sent from the central app is written in clear in the activity log and
  in the exports (it was already so). A PIN typed on the lock window is not.
- The screenshots in the older documents of Saad and Ghita show the old windows.
