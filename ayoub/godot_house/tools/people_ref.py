"""Makes the reference file for `godot -- --peopletest --ref=people_ref.json`.

Runs smart_ui/people.py (the rules of the central app) through a list of
scenes and writes where every person is, every 0.25 s. people_test.gd then
checks that scripts/people.gd gives the same answers.
    python tools/people_ref.py            (from ayoub/godot_house)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))          # ayoub/ (repo layout ayoub/godot_house)
from smart_ui.people import People, NAMES                    # noqa: E402

SEQ = [(0, "HOME"), (20, "PARTY"), (60, "GOOD_NIGHT"), (90, "MORNING"), (110, "EMERGENCY"),
       (125, "MOVIE"), (140, "CLEANING"), (175, "LEAVE_HOME")]

people, looks, current, since, k, t = People(0.0), [], "AWAY", 0.0, 0, 0.0
while t <= 200:
    while k < len(SEQ) and SEQ[k][0] <= t + 1e-9:
        people.follow(SEQ[k][1], current, t - since, 0.0, t)
        current, since, k = SEQ[k][1], t, k + 1
    for name in NAMES:
        look = people.look(name, t)
        looks.append([round(t, 2), name, round(look.x, 3), round(look.y, 3), round(look.heading, 2), look.action])
    t = round(t + 0.25, 2)
out = os.path.join(HERE, "people_ref.json")
json.dump({"seq": SEQ, "looks": looks}, open(out, "w"))
print(f"{len(looks)} looks -> {out}")
