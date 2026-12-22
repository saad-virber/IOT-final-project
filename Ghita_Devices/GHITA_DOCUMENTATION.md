# Smart lighting and air purifier

## Smart lighting

The LIGHT subsystem simulates four independently controlled rooms: LIVING,
KITCHEN, BEDROOM and HALL. Each room stores its power, brightness and color.
The device window displays a bulb and current settings for each room.
Local buttons toggle individual rooms. Commands from the central application
update the same state and redraw the window.

### Commands

| Command | Effect |
|---|---|
| `LIGHT:ON:LIVING` | Switch on the living room |
| `LIGHT:OFF:HALL` | Switch off the hall |
| `LIGHT:ON_ALL` / `LIGHT:OFF_ALL` | Switch every room on or off |
| `LIGHT:SET_BRIGHTNESS:LIVING,35` | Set brightness from 0 to 100 (1-100 also switches the room on, 0 switches it off) |
| `LIGHT:SET_COLOR:HALL,RED` | Set WARM, COOL, RED or BLUE |
| `LIGHT:STATUS` | Return current state |

State keys use the lowercase room name, followed by `_brightness` and
`_color` for the corresponding settings. For example, `living=ON`,
`living_brightness=35`, `living_color=BLUE`. Invalid parameters raise
the shared DeviceError, including E_BAD_PARAM and E_RANGE.

### Control logic

The handle method checks the command and parameters, then updates the
selected room. The state method returns the values for the central app.
The refresh_ui method draws the four bulbs with brightness and color
applied. The shared device base sends the response and state.

### Connected lighting screenshots

![Lighting online with rooms off](screenshots/lighting_online_off.png)

![Lighting online with different colors and brightness levels](screenshots/lighting_online_colors.png)

## Air purifier

The PURIFIER subsystem simulates a fan and an air-quality reading. Its
window shows a rotating fan, the current PM2.5 reading and a colored bar.
The controls allow power and speed changes. Smoke! raises the simulated
reading to 180 for a demonstration.

### Commands and state

| Command | Effect |
|---|---|
| `PURIFIER:ON` / `PURIFIER:OFF` | Switch power |
| `PURIFIER:SET_SPEED:1` | Select level 1 |
| `PURIFIER:SET_SPEED:2` / `PURIFIER:SET_SPEED:3` | Select a higher level |
| `PURIFIER:SET_SPEED:AUTO` | Select level from the current reading |
| Any `SET_SPEED` | Also switches the purifier on |
| `PURIFIER:STATUS` | Return current state |

The state contains `power`, `speed`, `level` and `pm25`. Level is zero
when off. In AUTO, readings below 35 select level 1, readings below 75
select level 2, and higher readings select level 3. While running, the
simulated reading falls by the current level each second, down to 10.
An AQI event is emitted every five seconds and when Smoke! is pressed.
The central application can use that event in an automation rule.

### Connected purifier screenshots

![Purifier online and off](screenshots/purifier_online_off.png)

![Purifier online and running in AUTO mode](screenshots/purifier_online_on.png)

## Verification

In PowerShell, from Ghita_Devices, run `$env:PYTHONPATH = "..\ayoub"`,
then `python -m unittest test_ghita_devices -v`.
These tests exercise device logic. Record the team’s full integration
results and screenshots separately after running the central application.
