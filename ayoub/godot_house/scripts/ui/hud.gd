## On-screen UI, built in code so it is easy to read:
##  - connection status (top left) and key help (top right)
##  - crosshair + "[E] Smart AC" hint
##  - live protocol log (bottom left): every line in and out of the socket
##  - event toasts (top centre)
## The device controls live on the phone (scripts/ui/phone.gd).
extends CanvasLayer

const LOG_LINES := 9

var _status: Label     ## "SERVER LIVE 127.0.0.1 : 5000" pill, like the central app header
var _devices: Label    ## "11 OF 11 DEVICES ONLINE" pill
var _clock: Label
var _hint: Label
var _log: RichTextLabel
var _toast: Label
var _toast_time := 0.0
var _log_lines: Array[String] = []



func _ready() -> void:
	_build()
	IoT.connection_changed.connect(_on_connection)
	IoT.line_logged.connect(_on_line)
	IoT.device_event.connect(_on_event)
	IoT.device_online.connect(func(_d, _o): _count_devices())
	IoT.device_state.connect(func(_d, _s): _count_devices())
	_on_connection(IoT.is_connected_to_app())


func _process(delta: float) -> void:
	_clock.text = Time.get_time_string_from_system()
	if _toast_time > 0.0:
		_toast_time -= delta
		_toast.modulate.a = clamp(_toast_time, 0.0, 1.0)


var _log_wanted := true


func show_log(on: bool) -> void:
	_log.visible = on and _log_wanted


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_log"):
		_log_wanted = not _log_wanted
		_log.visible = _log_wanted


# ------------------------------------------------------------- signals ---

func on_focus_changed(device: SmartDevice, room: String) -> void:
	if device == null:
		_hint.text = ""
	else:
		var extra := (" - " + room) if room != "" else ""
		_hint.text = "  E   %s%s  ·  %s  " % [device.display_name, extra, device.device_id]


func _on_connection(connected: bool) -> void:
	if connected:
		_pill(_status, "SERVER LIVE   %s : %d" % [IoT.host, IoT.port], Dar.GREEN)
	else:
		_pill(_status, "NO LINK, RETRYING   %s : %d" % [IoT.host, IoT.port], Dar.RED)
	_count_devices()


func _count_devices() -> void:
	var n := 0
	for d in IoT.online:
		if IoT.online[d]:
			n += 1
	var total := maxi(IoT.catalog.size(), 11)
	_pill(_devices, "%d OF %d DEVICES ONLINE" % [n, total], Dar.GREEN if n == total else Dar.AMBER if n > 0 else Dar.RED)


## A rounded label with a coloured border (the pills of the central app).
func _pill(l: Label, text: String, color: Color) -> void:
	l.text = text
	l.add_theme_color_override("font_color", color)
	var s := StyleBoxFlat.new()
	s.bg_color = Color(Dar.BG, 0.85)
	s.border_color = Color(color, 0.7)
	s.set_border_width_all(1)
	s.set_corner_radius_all(14)
	s.content_margin_left = 14
	s.content_margin_right = 14
	s.content_margin_top = 5
	s.content_margin_bottom = 5
	l.add_theme_stylebox_override("normal", s)


func _on_line(direction: String, line: String) -> void:
	if line.begins_with("PING|") or line.begins_with("PONG|"):
		return  # heartbeats would flood the log
	if line.begins_with("EVT|") and (line.contains(":STATE:") or line.contains(":TEMP:") or line.contains(":AQI:")):
		return  # periodic updates would flood the log; the ACK lines show state too
	# same colours as the Activity tab: CMD cyan, ACK green, ERR red, EVT amber, HELLO violet
	var kind := line.get_slice("|", 0)
	var c: Color = Dar.KIND.get(kind, Dar.CYAN if direction == "OUT" else Dar.MUTED)
	if direction == "INFO":
		c = Dar.FAINT
	var color := "#" + c.to_html(false)
	if line.length() > 95:
		line = line.substr(0, 92) + "..."
	var arrow: String = {"OUT": "→", "IN": "←", "INFO": "•"}.get(direction, " ")
	_log_lines.append("[color=%s]%s %s[/color]" % [color, arrow, line.replace("[", "[lb]")])
	while _log_lines.size() > LOG_LINES:
		_log_lines.pop_front()
	_log.text = "\n".join(_log_lines)


func _on_event(device: String, event: String, params: String) -> void:
	if event in ["TEMP", "AQI"]:
		return  # periodic telemetry: visible in the log, no pop-up
	if device == "SYS" and event == "SCENARIO_STEP":
		show_toast("Scenario  " + params)
	else:
		show_toast("%s  %s  %s" % [device, event, params])


func show_toast(text: String) -> void:
	_toast.text = text
	_toast_time = 4.0
	_toast.modulate.a = 1.0


# --------------------------------------------------------------- build ---

func _build() -> void:
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	# header like the central app: logo, DAR, Smart home control, pills, clock
	var bar := HBoxContainer.new()
	bar.add_theme_constant_override("separation", 12)
	bar.position = Vector2(16, 12)
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(bar)
	var logo := TextureRect.new()
	logo.texture = load("res://assets/ui/logo.png")
	logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	logo.custom_minimum_size = Vector2(40, 40)
	bar.add_child(logo)
	var brand := _label(bar, 30)
	brand.text = Dar.BRAND
	brand.add_theme_color_override("font_color", Dar.TEXT)
	var tagline := _label(bar, 15)
	tagline.text = "Smart home control  ·  3D house"
	tagline.add_theme_color_override("font_color", Dar.MUTED)
	tagline.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_status = _label(bar, 14)
	_status.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_devices = _label(bar, 14)
	_devices.size_flags_vertical = Control.SIZE_SHRINK_CENTER

	_clock = _label(root, 30)
	_clock.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_clock.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_clock.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
	_clock.add_theme_color_override("font_color", Dar.TEXT)

	var help := _label(root, 14)
	help.text = "WASD walk · Shift run · Space jump · V camera · Wheel zoom · E use device · Tab phone\nM plan view · 1 Home · 2 Leave home · N day/night · L activity · Esc mouse"
	help.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	help.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	help.grow_vertical = Control.GROW_DIRECTION_BEGIN
	help.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
	help.add_theme_color_override("font_color", Dar.MUTED)

	var cross := _label(root, 22)
	cross.text = "+"
	cross.grow_horizontal = Control.GROW_DIRECTION_BOTH
	cross.grow_vertical = Control.GROW_DIRECTION_BOTH
	cross.set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)

	_hint = _label(root, 20)
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_hint.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_hint.anchor_top = 0.5
	_hint.anchor_bottom = 0.5
	_hint.offset_top = 36
	_hint.offset_bottom = 70
	_hint.add_theme_color_override("font_color", Dar.CYAN)
	var hs := StyleBoxFlat.new()
	hs.bg_color = Color(Dar.BG, 0.85)
	hs.border_color = Color(Dar.CYAN, 0.6)
	hs.set_border_width_all(1)
	hs.set_corner_radius_all(12)
	hs.content_margin_top = 4
	hs.content_margin_bottom = 4
	_hint.add_theme_stylebox_override("normal", hs)

	_toast = _label(root, 22)
	_toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toast.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_toast.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 60)
	_toast.add_theme_color_override("font_color", Dar.AMBER)
	var ts := StyleBoxFlat.new()
	ts.bg_color = Color(Dar.SURFACE, 0.92)
	ts.border_color = Color(Dar.VIOLET, 0.7)
	ts.set_border_width_all(1)
	ts.set_corner_radius_all(14)
	ts.content_margin_left = 16
	ts.content_margin_right = 16
	ts.content_margin_top = 6
	ts.content_margin_bottom = 6
	_toast.add_theme_stylebox_override("normal", ts)
	_toast.modulate = Color(1, 1, 1, 0)

	_log = RichTextLabel.new()
	_log.bbcode_enabled = true
	_log.scroll_active = false
	_log.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_log.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	_log.offset_left = 16
	_log.offset_right = 760
	_log.offset_top = -300
	_log.offset_bottom = -12
	_log.add_theme_font_size_override("normal_font_size", 15)
	_log.add_theme_constant_override("outline_size", 4)
	_log.add_theme_color_override("font_outline_color", Dar.BG)
	root.add_child(_log)


func _label(parent: Control, size: int) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_constant_override("outline_size", 5)
	l.add_theme_color_override("font_outline_color", Dar.BG)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(l)
	return l
