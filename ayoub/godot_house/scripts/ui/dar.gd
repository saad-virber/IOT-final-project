## DAR - the look of the central app (ayoub/smart_ui/theme.py) in Godot.
## Same colours, and the same short texts as the name plates on the
## central app's plan (house.py summary()), so the 3D house and the
## Tkinter windows say the same words.
class_name Dar

const BRAND := "DAR"
const BG := Color("#0a1222")
const SURFACE := Color("#101b31")
const RAISED := Color("#17253f")
const HOVER := Color("#1f3152")
const LINE := Color("#27395b")
const TEXT := Color("#e6eef9")
const MUTED := Color("#9db0cc")
const FAINT := Color("#7389a9")
const OFF := Color("#53668a")
const CYAN := Color("#4fe0ea")
const TEAL := Color("#1d8f9c")
const VIOLET := Color("#a78bfa")
const AMBER := Color("#ffb454")
const GREEN := Color("#4fd6a0")
const RED := Color("#ff7b83")
const LAMP := {"WARM": Color("#ffc06f"), "COOL": Color("#cfe6ff"), "RED": Color("#ff4a4a"), "BLUE": Color("#3f7bff")}
const KIND := {"CMD": CYAN, "ACK": GREEN, "ERR": RED, "EVT": AMBER, "HELLO": VIOLET, "INFO": FAINT}
const ROOM_NAMES := {"KITCHEN": "KITCHEN", "HALL": "HALL", "LIVING": "LIVING ROOM", "BEDROOM": "BEDROOM"}


static func num(s: Dictionary, key: String, default := 0.0) -> float:
	var v := str(s.get(key, ""))
	return v.to_float() if v.is_valid_float() else default


## Same limits as the purifier's AUTO mode: good < 35 <= medium < 75 <= bad.
static func air_color(pm: float) -> Color:
	return GREEN if pm < 35 else AMBER if pm < 75 else RED


static func air_word(pm: float) -> String:
	return "GOOD" if pm < 35 else "MEDIUM" if pm < 75 else "BAD"


## [word, colour] - what the air conditioner is doing (theme.ac_mode).
static func ac_mode(s: Dictionary) -> Array:
	if str(s.get("power", "")) != "ON":
		return ["OFF", FAINT]
	var room := num(s, "room")
	var goal := num(s, "temp")
	var mode := str(s.get("mode", ""))
	if mode == "FAN":
		return ["FAN ONLY", CYAN]
	if mode != "COOL" and room < goal:
		return ["HEATING", AMBER]
	if mode != "HEAT" and room > goal:
		return ["COOLING", CYAN]
	return ["AT TARGET", AMBER if mode == "HEAT" else CYAN]


static func _g(s: Dictionary, k: String, d := "?") -> String:
	return str(s.get(k, d))


## [text, colour] for the name plate of a device (house.py summary()).
static func summary(device: String, s: Dictionary) -> Array:
	match device:
		"AC":
			var m := ac_mode(s)
			return ["off" if m[0] == "OFF" else "%s°C %s" % [_g(s, "temp"), (m[0] as String).to_lower()], m[1]]
		"LOCK":
			if _g(s, "keypad") == "BLOCKED":
				return ["%s, keypad blocked" % _g(s, "state").to_lower(), RED]
			return [_g(s, "state").to_lower(), CYAN if _g(s, "state") == "LOCKED" else AMBER]
		"PURIFIER":
			var pm := num(s, "pm25")
			return ["PM2.5 %d %s%s" % [roundi(pm), air_word(pm).to_lower(), "" if _g(s, "power") == "ON" else ", off"], air_color(pm)]
		"VACUUM":
			var st := _g(s, "status")
			var busy := st in ["CLEANING", "DOCKING"]
			var extra := (" %s%%" % _g(s, "progress")) if st == "CLEANING" else (", %s%%" % _g(s, "battery"))
			return [st.to_lower() + extra, CYAN if busy else AMBER if st == "PAUSED" else FAINT]
		"WASHER":
			var st := _g(s, "status")
			if st in ["RUNNING", "PAUSED"]:
				var paused := st == "PAUSED"
				return ["%s %s s%s" % [_g(s, "phase", "").to_lower(), _g(s, "remaining", ""), ", paused" if paused else ""], AMBER if paused else CYAN]
			return [st.to_lower(), GREEN if st == "DONE" else FAINT]
		"TV":
			if _g(s, "power") != "ON":
				return ["off", FAINT]
			return ["door camera" if _g(s, "input") == "CAMERA" else "channel %s" % _g(s, "channel"), CYAN]
		"CURTAIN":
			var p := num(s, "position")
			return ["open" if p == 0 else "closed" if p == 100 else "%d%% closed" % roundi(p), CYAN if p < 100 else FAINT]
		"FRIDGE":
			var open := _g(s, "door") == "OPEN"
			return ["%s°C%s" % [_g(s, "inside"), ", door open" if open else ""], AMBER if open else CYAN]
		"DOORBELL":
			return ["no ring yet" if _g(s, "last_ring", "-") == "-" else "rang %s" % _g(s, "last_ring"), FAINT]
		"SPRINKLER":
			var on := _g(s, "status") == "WATERING"
			return ["watering %s s" % _g(s, "remaining", "") if on else "idle", CYAN if on else FAINT]
		"LIGHT":
			var n := 0
			for r in ["living", "kitchen", "bedroom", "hall"]:
				if _g(s, r) == "ON":
					n += 1
			return ["%d of 4 rooms lit" % n, AMBER if n else FAINT]
	return ["", CYAN]


## Text of one room on the plan: "45% warm" or "off".
static func room_summary(s: Dictionary, room: String) -> Array:
	var r := room.to_lower()
	if _g(s, r) != "ON":
		return ["off", FAINT]
	var color := _g(s, r + "_color", "WARM")
	return ["%s%% %s" % [_g(s, r + "_brightness", "100"), color.to_lower()], LAMP.get(color, AMBER)]
