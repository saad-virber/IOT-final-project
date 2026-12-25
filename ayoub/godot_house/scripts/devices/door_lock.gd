## Smart door lock + the front door itself.
## State keys: state (LOCKED / UNLOCKED), auto_lock, alarm (YES/NO)
## Unlocked -> the door swings open. Locked -> it closes.
extends SmartDevice

@export var open_angle := 100.0

@onready var pivot: Node3D = $DoorPivot
@onready var led_out: CSGBox3D = $KeypadOutside/Led
@onready var led_in: CSGBox3D = $KeypadInside/Led
@onready var label_out: Label3D = $KeypadOutside/Display

var _target_angle := 0.0
var _alarm := 0.0
var _held := false   ## people walk through: the door opens for them (only in 3D)


## people_view.gd: somebody is in the doorway -> open, even when locked
## (they have a key). Only the picture; the lock's state does not change.
func hold_open(on: bool) -> void:
	_held = on


func _apply_state() -> void:
	var unlocked := is_online and s("state") == "UNLOCKED"
	_target_angle = open_angle if unlocked else 0.0
	# DAR colours: locked = cyan, unlocked = amber, keypad blocked = red
	var c := Dar.AMBER if unlocked else Dar.CYAN
	var text := s("state", "?")
	if is_online and s("keypad") == "BLOCKED":
		c = Dar.RED
		text += "\nKEYPAD BLOCKED"
	elif is_online and s("wrong", "0") != "0":
		text += "\nwrong PIN %s/3" % s("wrong")
	if not is_online:
		c = Dar.OFF
		text = "OFFLINE"
	for led in [led_out, led_in]:
		set_emission(led, c, 3.0)
	label_out.text = text
	label_out.modulate = c


func _on_event(event: String, kv: Dictionary, _raw: String) -> void:
	match event:
		"ALARM":
			_alarm = 6.0
		"UNLOCKED":
			label_out.text = "UNLOCKED (%s)" % kv.get("source", "?")


func _process(delta: float) -> void:
	var target := open_angle if _held else _target_angle
	pivot.rotation_degrees.y = move_toward(pivot.rotation_degrees.y, target, delta * 160.0)
	if _alarm > 0.0:
		_alarm -= delta
		var on := int(_alarm * 5.0) % 2 == 0
		for led in [led_out, led_in]:
			set_emission(led, Color(1, 0, 0) if on else Color(0.1, 0, 0), 6.0)
		label_out.text = "ALARM"
		if _alarm <= 0.0:
			_apply_state()
