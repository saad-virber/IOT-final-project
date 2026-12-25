## The people of the house in 3D: the owner and nine party guests.
##
## The central app sends, when a scenario starts (and when Godot connects):
##     EVT|0|SYS:PEOPLE:scene=PARTY,before=HOME,lasted=62.0,age=0.0
## people.gd (a port of smart_ui/people.py) turns that into where every
## person is at every moment, the same as on the central app's plan and in
## the device windows. This node only draws them, and opens the front
## door while somebody walks through it.
class_name PeopleView
extends Node3D

const KK := "res://assets/character/"
const WEAPONS := ["1H_Axe_Offhand", "Barbarian_Round_Shield", "1H_Axe", "2H_Axe", "1H_Sword_Offhand", "Badge_Shield",
	"Rectangle_Shield", "Round_Shield", "Spike_Shield", "1H_Sword", "2H_Sword", "Spellbook", "Spellbook_open",
	"1H_Wand", "2H_Staff", "Knife_Offhand", "1H_Crossbow", "2H_Crossbow", "Knife", "Throwable"]
## How each person looks: free KayKit characters (CC0) without weapons or
## capes, wearing the clothes colours of smart_ui/people_view.py (LOOKS:
## top, legs). style there: short hair, long hair, scarf (= the hood here).
const CAPES := ["Knight_Helmet", "Knight_Cape", "Barbarian_Hat", "Barbarian_Cape", "Mage_Hat", "Mage_Cape",
	"Rogue_Cape", "Mug"]
const LOOKS := {
	#           model                        top        legs       scale
	"OWNER": [KK + "Knight.glb", "#22b3c1", "#33456b", 0.82],
	"GUEST1": [KK + "Mage.glb", "#e0567a", "#3a3f5c", 0.76],
	"GUEST2": [KK + "Barbarian.glb", "#f0b64a", "#4a5f86", 0.8],
	"GUEST3": [KK + "Rogue_Hooded.glb", "#6c55b0", "#4a3f78", 0.77],
	"GUEST4": [KK + "Rogue.glb", "#5fae6e", "#55606e", 0.8],
	"GUEST5": [KK + "Rogue_Hooded.glb", "#c4574b", "#7a3a36", 0.75],
	"GUEST6": [KK + "Knight.glb", "#e8eef5", "#2f4f7a", 0.79],
	"GUEST7": [KK + "Mage.glb", "#ff8f4a", "#6a4a78", 0.75],
	"GUEST8": [KK + "Barbarian.glb", "#4b7fe0", "#8a8f9c", 0.84],
	"GUEST9": [KK + "Mage.glb", "#e9d04f", "#28705f", 0.77],
}

var people := People.new(0.0)
var persons := {}          ## name -> Person
var got_people_line := false
var _lock: Node = null
var _door_open := false


func _ready() -> void:
	name = "People"
	for n in People.NAMES:
		var p := Person.new()
		var l: Array = LOOKS[n]
		var look_def := {"model": l[0], "top": Color(l[1]), "legs": Color(l[2]), "scale": l[3], "hide": CAPES + WEAPONS}
		add_child(p)
		p.setup(n, look_def)
		persons[n] = p
	people = People.new(now())
	IoT.device_event.connect(_on_event)
	_lock = get_tree().root.find_child("Lock", true, false)


static func now() -> float:
	return Time.get_ticks_msec() / 1000.0


func _on_event(device: String, event: String, params: String) -> void:
	if device != "SYS":
		return
	var kv := {}
	for pair in params.split(","):
		var i := pair.find("=")
		if i > 0:
			kv[pair.substr(0, i)] = pair.substr(i + 1)
	if event == "PEOPLE":
		got_people_line = true
		follow(kv.get("scene", "AWAY"), kv.get("before", "AWAY"), float(kv.get("lasted", "0")), float(kv.get("age", "0")))
	elif event == "SCENARIO_STEP" and not got_people_line:
		# an older central app without the PEOPLE line: start the scene at its first step
		var scene: String = kv.get("scenario", "")
		if scene != "" and scene != people.scene:   # steps of a parallel scenario come in any order
			follow(scene, people.scene, now() - people.since, 0.0)


func follow(scene: String, before: String, lasted: float, age: float) -> void:
	people.follow(scene, before, lasted, age, now())


func _process(delta: float) -> void:
	var t := now()
	for n in persons:
		(persons[n] as Person).show_look(people.look(n, t), delta)
	var open := people.at_door(t)
	if open != _door_open and _lock and _lock.has_method("hold_open"):
		_lock.hold_open(open)
	_door_open = open


## How many people can be seen (HUD, tests)
func count_visible() -> int:
	return people.everybody(now()).size()
