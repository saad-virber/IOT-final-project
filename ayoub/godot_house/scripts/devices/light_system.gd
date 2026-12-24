## Smart lighting system: one device (LIGHT) that owns one lamp per room.
## State keys per room (room in lower case):
##   living=ON, living_brightness=80, living_color=WARM
## Children of this node named Lamp_LIVING, Lamp_KITCHEN ... each contain
## an OmniLight3D "Light" and an emissive "Shade".
extends SmartDevice

const ROOMS := ["LIVING", "KITCHEN", "BEDROOM", "HALL"]
const COLORS := Dar.LAMP   # the same lamp colours as the central app
const MAX_ENERGY := 2.2

var _target := {}  ## room -> target energy (for smooth fades)
var _plates := {}  ## room -> Label3D "LIVING ROOM  45% warm", like the plan


func _ready() -> void:
	for room in ROOMS:
		var lamp := get_node_or_null("Lamp_" + room)
		if lamp == null:
			continue
		var l := Label3D.new()
		l.name = "Plate"
		l.position = Vector3(0, 2.35, 0)
		l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		l.font_size = 44
		l.pixel_size = 0.003
		l.add_to_group("dar_plates")
		l.outline_size = 16
		l.outline_modulate = Dar.BG
		l.visibility_range_end = 11.0
		l.visibility_range_begin = 1.6
		lamp.add_child(l)
		_plates[room] = l
	super()


func _apply_state() -> void:
	for room in ROOMS:
		var lamp := get_node_or_null("Lamp_" + room)
		if lamp == null:
			continue
		var key: String = room.to_lower()
		var on := is_online and s(key) == "ON"
		var brightness := s(key + "_brightness", "100").to_float() / 100.0
		var color: Color = COLORS.get(s(key + "_color", "WARM"), COLORS["WARM"])
		var light: OmniLight3D = lamp.get_node("Light")
		light.light_color = color
		var max_energy: float = light.get_meta("max_energy", MAX_ENERGY)
		_target[room] = max_energy * brightness if on else 0.0
		set_emission(lamp.get_node("Shade"), color if on else Color(0.25, 0.25, 0.25), 4.0 * brightness if on else 0.0)
		if _plates.has(room):
			var rs: Array = Dar.room_summary(state, room) if is_online else ["offline", Dar.OFF]
			_plates[room].text = "%s  %s" % [Dar.ROOM_NAMES[room], rs[0]]
			_plates[room].modulate = rs[1]
		var sw := lamp.get_node_or_null("Switch/Led")
		if sw:
			set_emission(sw, Color(0.2, 1.0, 0.3) if on else Color(1.0, 0.3, 0.2), 2.0)


func _process(delta: float) -> void:
	for room in _target.keys():
		var light: OmniLight3D = get_node("Lamp_" + room + "/Light")
		light.light_energy = move_toward(light.light_energy, _target[room], delta * 4.0)
		light.visible = light.light_energy > 0.01


func describe_state() -> String:
	if not is_online:
		return "OFFLINE"
	var lines := PackedStringArray()
	for room in ROOMS:
		var k: String = room.to_lower()
		lines.append("%-8s %-3s  %s%%  %s" % [room, s(k, "OFF"), s(k + "_brightness", "100"), s(k + "_color", "WARM")])
	return "\n".join(lines)
