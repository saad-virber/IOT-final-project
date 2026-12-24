## Air purifier in the living-room corner.
## State keys: power, speed (1,2,3,AUTO), pm25, level (speed actually used)
extends SmartDevice

@onready var ring: CSGTorus3D = $Ring
@onready var fan: Node3D = $Fan
@onready var display: Label3D = $Display

var _spin := 0.0


static func aqi_color(pm: float) -> Color:
	return Dar.air_color(pm)   # good < 35 <= medium < 75 <= bad, like the app


func _apply_state() -> void:
	var on := is_online and s("power") == "ON"
	var pm := s("pm25", "0").to_float()
	if not is_online:
		display.text = "PURIFIER\nOFFLINE"
		set_emission(ring, Color(0.3, 0.3, 0.3), 0.0)
		_spin = 0.0
		return
	set_emission(ring, aqi_color(pm), 3.0 if on else 0.6)
	display.text = "PM2.5 %d\n%s" % [int(pm), ("speed " + s("speed")) if on else "OFF"]
	display.modulate = aqi_color(pm)
	var level := s("level", s("speed", "1"))
	# motion.py: FAN turns per second for each fan level
	_spin = (level.to_float() if level.is_valid_float() else 1.0) * Motion.FAN * TAU if on else 0.0


func _process(delta: float) -> void:
	fan.rotate_y(_spin * delta)
