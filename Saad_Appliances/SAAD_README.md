# Saad's appliance milestone

The December 22 milestone covers the AC, vacuum and washer windows. The
integration report and device documentation are scheduled for December 26.

## Files

- ac_device.py — AC power, target temperature, mode, fan and room temperature
- vacuum_device.py — cleaning, pausing, docking, battery and progress
- washer_device.py — wash programs, phases, pause/resume and countdown
- appliance_ui.py — small parameter helper (the window design is in ../ayoub/smart_ui)
- test_appliances.py — offline behavior tests

These files use device_base.py and protocol.py from the ayoub/ folder.
Keep the project folder layout intact.

## Run

The easiest way is `python run_all.py` in ayoub/, which starts everything.

To start the devices one by one, first run `python central_app.py` in ayoub/.
Then open one PowerShell window in this folder for each device:

    $env:PYTHONPATH = "..\ayoub"
    python ac_device.py
    python vacuum_device.py
    python washer_device.py

To test appliance behavior without opening windows:

    $env:PYTHONPATH = "..\ayoub"
    python -m unittest test_appliances -v

The shared catalog, simulator and team tests are in ayoub/. See
SAAD_TECHNICAL_DOCUMENTATION.md and SAAD_INTEGRATION_REPORT.pdf for
current evidence and pending demonstration checks.

## Technical notes

Each appliance subclasses DeviceApp. Its handle() processes a command,
state() returns the current values, and tick() advances the simulation
once per second. The base class handles messages and invokes refresh_ui()
to redraw the appliance window.

The AC moves room temperature toward its target while running. SET_TEMP
also switches the AC on. FAN mode leaves room temperature unchanged.

The vacuum starts from DOCKED, cleans along a zigzag path, and can pause,
stop or dock. It returns to the dock after completion or low battery.
Docking takes six ticks. Charging occurs while docked.

The washer runs FILL, WASH, RINSE and SPIN in order. Each program has
different phase durations. Pausing preserves the remaining time.

Capture screenshots and actual message logs after the team runs the full
system. Use those results for the December 26 documentation and report.

