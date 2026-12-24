## Washing machine in the laundry corner of the kitchen.
## State keys: status (IDLE, RUNNING, PAUSED, DONE), program, phase, remaining
extends SmartDevice

const PHASE_SPEED := Motion.DRUM   # degrees per second, same as motion.py

@onready var drum: Node3D = $Drum
@onready var display: Label3D = $Display
@onready var led: CSGBox3D = $Led

var _speed := 0.0
var _shake := 0.0
var _base_pos := Vector3.ZERO
var _flash := 0.0


func _ready() -> void:
	_base_pos = position
	super()


func _apply_state() -> void:
	if not is_online:
		display.text = "WASHER\nOFFLINE"
		_speed = 0.0
		set_emission(led, Color(0.3, 0.3, 0.3), 0.0)
		return
	var status := s("status", "IDLE")
	var phase := s("phase", "-")
	if status == "RUNNING":
		_speed = deg_to_rad(PHASE_SPEED.get(phase, 60.0))
		var rem := s("remaining", "0").to_int()
		display.text = "%s  %s\n%d:%02d left" % [s("program"), phase, rem / 60, rem % 60]
		set_emission(led, Color(0.2, 0.6, 1.0), 3.0)
	else:
		_speed = 0.0
		display.text = "WASHER\n" + status
		set_emission(led, Color(0.2, 1.0, 0.3) if status == "DONE" else Color(0.6, 0.6, 0.6), 2.0)
	_shake = 0.012 if phase == "SPIN" and status == "RUNNING" else 0.0


func _on_event(event: String, _kv: Dictionary, _raw: String) -> void:
	if event == "DONE":
		_flash = 3.0


func _process(delta: float) -> void:
	drum.rotate_object_local(Vector3.FORWARD, _speed * delta)
	if _shake > 0.0:
		position = _base_pos + Vector3(randf_range(-_shake, _shake), 0, randf_range(-_shake, _shake))
	else:
		position = _base_pos
	if _flash > 0.0:
		_flash -= delta
		if _tag:
			_tag.visible = int(_flash * 4.0) % 2 == 0
	elif _tag:
		_tag.visible = true
