## Smart TV on the living-room wall. State: power, channel, volume, input
extends SmartDevice

@onready var screen: GeometryInstance3D = $Screen
@onready var info: Label3D = $Info
var _info_time := 0.0


func _apply_state() -> void:
	var on := is_online and s("power") == "ON"
	var mat := screen.material_override as ShaderMaterial
	mat.set_shader_parameter("power", 1.0 if on else 0.0)
	mat.set_shader_parameter("channel", s("channel", "1").to_float())
	mat.set_shader_parameter("camera", 1.0 if s("input") == "CAMERA" else 0.0)
	if on:
		info.text = "DOOR CAMERA" if s("input") == "CAMERA" else "CH %s   VOL %s" % [s("channel"), s("volume")]
		_info_time = 3.0
	else:
		info.text = "" if is_online else "TV OFFLINE"


func _process(delta: float) -> void:
	if _info_time > 0.0:
		_info_time -= delta
		info.modulate.a = clamp(_info_time, 0.0, 1.0)
