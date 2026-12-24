## Garden sprinkler. State: status (IDLE / WATERING), remaining, water_l
extends SmartDevice

@onready var head: Node3D = $Head
@onready var water: GPUParticles3D = $Head/Water
@onready var display: Label3D = $Display
var _on := false


func _apply_state() -> void:
	_on = is_online and s("status") == "WATERING"
	water.emitting = _on
	if not is_online:
		display.text = "SPRINKLER OFFLINE"
	elif _on:
		display.text = "WATERING  %ss" % s("remaining")
	else:
		display.text = "SPRINKLER  %s L used" % s("water_l", "0")


func _process(delta: float) -> void:
	head.position.y = move_toward(head.position.y, 0.25 if _on else 0.05, delta * 0.5)
	if _on:
		head.rotate_y(delta * Motion.JET_TURN)
