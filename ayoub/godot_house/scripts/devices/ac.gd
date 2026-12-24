## Smart air conditioner on the living-room wall.
## State keys: power, temp (target), room (measured), mode, fan
extends SmartDevice

const MODE_COLORS := {
	"COOL": Color(0.35, 0.75, 1.0),
	"HEAT": Color(1.0, 0.55, 0.2),
	"FAN": Color(0.9, 0.9, 0.9),
	"AUTO": Color(0.5, 1.0, 0.6),
}

@onready var led: CSGBox3D = $Led
@onready var display: Label3D = $Display
@onready var air: GPUParticles3D = $Air
@onready var louver: Node3D = $Louver

var _louver_target := 0.0


func _apply_state() -> void:
	var on := is_online and s("power") == "ON"
	# same words and colours as the AC window: COOLING = cyan, HEATING = amber
	var m: Array = Dar.ac_mode(state)
	var color: Color = m[1]
	if not is_online:
		display.text = "AC\nOFFLINE"
		display.modulate = Dar.OFF
		set_emission(led, Dar.OFF, 0.0)
	elif on:
		display.text = "%s°C\n%s  room %s°C" % [s("temp", "?"), m[0], s("room", "?")]
		display.modulate = color
		set_emission(led, color, 3.0)
	else:
		display.text = "OFF  room %s°C" % s("room", "?")
		display.modulate = Dar.FAINT
		set_emission(led, Dar.RED, 1.0)
	air.emitting = on
	var pm := air.process_material as ParticleProcessMaterial
	if pm:
		pm.color = color
		var fan := s("fan", "MID")
		pm.initial_velocity_min = 1.6 * Motion.AIR.get(fan, 0.6)   # motion.py AIR
		pm.initial_velocity_max = pm.initial_velocity_min * 1.4
	_louver_target = -35.0 if on else 0.0


func _process(delta: float) -> void:
	louver.rotation_degrees.x = lerp(louver.rotation_degrees.x, _louver_target, delta * 3.0)
