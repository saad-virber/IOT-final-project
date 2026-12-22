# Saad's appliance technical documentation

The AC, robot vacuum and washing machine are Python device programs. Each
inherits DeviceApp from the shared base in ayoub/. The base handles message
exchange and calls the device's handle(), tick() and refresh_ui() methods.
state() returns the values displayed by the central app. The Tkinter window
draws the current state. A tick represents one simulated second.

## Air conditioner (AC)

The AC stores power, target temperature (temp), room temperature (room),
mode and fan speed. ON and OFF switch power. SET_TEMP accepts 16-30 and
also switches the AC on. SET_MODE accepts COOL, HEAT, FAN or AUTO.
SET_FAN accepts LOW, MID or HIGH. STATUS returns the current state.

While powered on, the room temperature approaches the target by 0.1, 0.2
or 0.3 degrees per tick according to fan speed. COOL only lowers the
temperature and HEAT only raises it. FAN leaves temperature unchanged.
The device emits TEMP every five ticks. The window shows the target,
room temperature, mode and fan setting. Air arrows appear when powered on.

Example command bodies are AC:SET_TEMP:24 and AC:SET_FAN:HIGH.
The state returned after SET_TEMP:24 includes power=ON and temp=24.
An out-of-range temperature raises E_RANGE.

## Robot vacuum (VACUUM)

The vacuum stores status, battery percentage, cleaning progress and mode.
START begins or resumes cleaning. PAUSE suspends it, STOP changes status
to IDLE, and DOCK starts a six-tick return to the dock. SET_MODE accepts
QUIET, NORMAL or TURBO. STATUS returns the current state.

Cleaning speed determines progress and battery drain. Completion emits
DONE and starts docking. A battery below 15% during cleaning emits
BATTERY_LOW and starts docking. Arrival emits DOCKED. The dock charges
the battery by two percentage points per tick. START is refused with
E_STATE when the battery is below 15%. START while docking cancels the
return and begins a new cleaning cycle.

The window draws the robot on a zigzag route with a lighter trail over the
cleaned area. It drives back to the dock while DOCKING. The window also shows
the status and mode, a battery bar and a progress bar.

```
DOCKED --START--> CLEANING --PAUSE--> PAUSED
                     ^                  |
                     +------START-------+
CLEANING --DONE / low battery / DOCK--> DOCKING --6 ticks--> DOCKED
Any state --STOP--> IDLE
```

## Washing machine (WASHER)

The washer stores status, program, phase and remaining seconds in the
current phase. START accepts COTTON, QUICK or WOOL and defaults to
COTTON when no program is supplied. PAUSE suspends a running cycle,
RESUME continues a paused cycle, STOP returns to IDLE, and STATUS
returns the current state.

The phases are FILL, WASH, RINSE and SPIN. Each program uses its own
phase durations. A PHASE event is emitted at each phase change and DONE
at completion. The window shows the program, phase, countdown and drum.
The fill phase displays water. Pausing preserves the remaining time.

```
IDLE --START--> FILL --> WASH --> RINSE --> SPIN --> DONE
RUNNING --PAUSE--> PAUSED --RESUME--> RUNNING
RUNNING or PAUSED --STOP--> IDLE
```

## Verification and screenshots

Six offline Saad appliance tests passed on commit 7645425. They cover AC
temperature and modes, vacuum progress and docking, washer phases, and
invalid commands. They exercise device logic without opening windows.
The [screenshots](screenshots/) show AC, vacuum and washer states with ONLINE badges and message logs. They demonstrate connected device views. Full-team scenario results remain a separate integration check.

## Running the devices

From Saad_Appliances in PowerShell, set `$env:PYTHONPATH = "..\ayoub"`.
Run `python ac_device.py`, `python vacuum_device.py` and
`python washer_device.py` in separate terminals with the central app
running. Use `python -m unittest test_appliances -v` for offline tests.




