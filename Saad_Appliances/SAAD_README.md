# Saad's appliance milestone

The December 22 milestone covers the AC, vacuum and washer windows. The
integration report and device documentation are scheduled for December 26.

## Files

- ac_device.py — AC power, target temperature, mode, fan and room temperature
- vacuum_device.py — cleaning, pausing, docking, battery and progress
- washer_device.py — wash programs, phases, pause/resume and countdown
- appliance_ui.py — shared drawing and parameter helpers
- test_appliances.py — offline behavior tests

Place these files in the same folder as the team's device_base.py and
protocol.py. Keep the shared catalog and project folder layout intact.
These files use the supplied DeviceApp interface.

## Run

With Python installed, open a terminal in the folder containing the files.
Run each command in a separate terminal window:

    python central_app.py
    python ac_device.py
    python vacuum_device.py
    python washer_device.py

To test appliance behavior without opening windows:

    python -m unittest test_appliances -v

The six offline tests passed with the supplied device base and protocol.
The shared catalog, sim_devices.py, and team integration tests were not
provided. Confirm exact state keys, value conventions, event formats and
central-app compatibility against those files before merging. Full
central-app integration and visual window behavior remain to be checked.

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
