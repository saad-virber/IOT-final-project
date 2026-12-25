# The people in the house

The house is alive: when a scenario starts, the people react. You see the same
people in the central app, in the device windows and in the 3D house.

![Party](screenshots/people_party.jpg)

| Scenario | What the people do |
|---|---|
| (start) | Nobody is at home |
| HOME | The owner comes in, puts down the keys, opens the fridge, then sits on the sofa |
| PARTY | Nine guests arrive one after another: they dance, talk and drink in the living room, the kitchen and the bedroom |
| GOOD_NIGHT | The guests go home, the owner says goodbye and goes to bed |
| MOVIE | The guests go home, the owner sits on the sofa and watches TV |
| MORNING | The owner looks out of the window, cooks, then sits at the table |
| CLEANING | The owner fills the washing machine and works in the kitchen, away from the robot |
| STUDY | The owner reads on the sofa |
| LEAVE_HOME, VACATION | Everybody leaves |
| EMERGENCY | Everybody runs out and meets in front of the house |

**The door waits.** A step `LOCK:LOCK` of a scenario waits until the last person who leaves is
out (about 12 seconds after a party, never more than 15). So the door locks behind
them. Without people who leave, nothing waits. A `LOCK` command sent by hand never waits.

PARTY unlocks the door for the guests. When somebody goes out later and the lock is
already closed again (it locks by itself after 30 seconds), the house shows "LOCK by
hand": a locked door still opens from the inside, or with the key of the owner.

**In the device windows.** TV: who sits on the sofa. LIGHT: everybody, in the light of their
room. VACUUM: the living room from above. DOORBELL: who comes and goes. All the others
write who is in their room.

## How it works (to explain it)

1. A scenario starts. The central app sends one line to all the devices and viewers:

       EVT|0|SYS:PEOPLE:scene=GOOD_NIGHT,before=PARTY,lasted=62.0,age=0.0

   `before` is the scene before it, `lasted` how many seconds that one was on, `age` how
   old the new scene is. A window that opens later gets the same line, with a bigger age.
2. Every window has the same class `People` (`smart_ui/people.py`). It knows the stops
   of each person in each scene.
3. Between two stops a person walks over a graph of 33 crossroads. The shortest way is found
   with **Dijkstra's algorithm**, so nobody walks through a wall or the furniture.
4. The place of a person depends only on the time since the scene began. So all the
   windows show the same, and no position is sent over the network.

**The clothes and the light.** The pictures hold only materials (skin, hair, top ...). The program
puts the colours in the palette: the clothes of the person x the light of the room. That is why
a guest is red under a red lamp, with only three drawings for ten people.

To change who does what: edit the tables `SPOTS`, `OWNER` and `PARTY` in `people.py`.
A new scenario in `scenarios.json` works without changes; the people then stay where they are.
The Godot house has its own copy of these rules: change it there too.
