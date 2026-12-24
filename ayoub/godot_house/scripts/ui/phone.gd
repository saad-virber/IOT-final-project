## The smartphone remote (Tab, or E on a device).
##
## Every page is generated from shared/device_catalog.json:
##   home page   = one tile per device + the scenarios
##   device page = its live state + one row per command, with a number box
##                 for "int" params and a drop-down for "choice" params.
## Pressing a button sends CMD|id|DEVICE:COMMAND:PARAMS through IoT, the
## same way the Tkinter remote does. Adding a device to the JSON adds it
## here with no code change.
## Look: the DAR design of the central app (Dar = smart_ui/theme.py colours,
## the same device and scenario icons, the same short state texts).
extends CanvasLayer

signal toggled(open: bool)

const W := 400.0
const H := 760.0

var is_open := false
var _root: PanelContainer
var _title: Label
var _status: Label
var _body: VBoxContainer
var _scroll: ScrollContainer
var _result: Label
var _back: Button
var _device_id := ""
var _room := ""
var _state_label: Label
var _summary: Label   ## big text, e.g. "24°C cooling" (same as the plan's name plate)
var _pill: Label      ## ONLINE / OFFLINE
var _tiles := {}  ## device id -> Button on the home page
var _my_ids := {}


func _ready() -> void:
	_build()
	IoT.device_state.connect(_on_state)
	IoT.device_online.connect(func(d, _o): _on_state(d, IoT.states.get(d, {})))
	IoT.command_result.connect(_on_result)
	IoT.connection_changed.connect(func(_c): _update_status())
	_root.visible = false


func _unhandled_input(event: InputEvent) -> void:
	if is_open and event.is_action_pressed("toggle_mouse"):
		close()
		get_viewport().set_input_as_handled()


func toggle() -> void:
	if is_open:
		close()
	else:
		open_home()


func open_home() -> void:
	_device_id = ""
	_show_home()
	_open()


func open_device(id: String, room := "") -> void:
	_room = room
	_show_device(id)
	_open()


func close() -> void:
	is_open = false
	_root.visible = false
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	toggled.emit(false)


func _open() -> void:
	is_open = true
	_root.visible = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_update_status()
	toggled.emit(true)


# ---------------------------------------------------------------- pages ---

func _clear() -> void:
	for c in _body.get_children():
		c.queue_free()
	_tiles.clear()
	_state_label = null
	_scroll.scroll_vertical = 0


func _show_home() -> void:
	_clear()
	_title.text = "DAR  Smart home"
	_back.visible = false
	_result.text = ""
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 10)
	grid.add_theme_constant_override("v_separation", 10)
	_body.add_child(grid)
	for d in IoT.catalog:
		var b := Button.new()
		b.custom_minimum_size = Vector2(170, 76)
		b.focus_mode = Control.FOCUS_NONE
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.expand_icon = false
		b.add_theme_constant_override("h_separation", 10)
		b.add_theme_stylebox_override("normal", _tile_style(Dar.RAISED, Dar.LINE))
		b.add_theme_stylebox_override("hover", _tile_style(Dar.HOVER, Dar.CYAN))
		b.add_theme_stylebox_override("pressed", _tile_style(Dar.HOVER, Dar.CYAN))
		b.add_theme_font_size_override("font_size", 14)
		b.pressed.connect(_show_device.bind(d["id"]))
		grid.add_child(b)
		_tiles[d["id"]] = b
		_refresh_tile(d["id"])
	var sc := Label.new()
	sc.text = "SCENARIOS"
	sc.add_theme_font_size_override("font_size", 14)
	sc.add_theme_color_override("font_color", Dar.MUTED)
	_body.add_child(sc)
	var row := GridContainer.new()
	row.columns = 2
	row.add_theme_constant_override("h_separation", 10)
	row.add_theme_constant_override("v_separation", 8)
	_body.add_child(row)
	for name in IoT.scenarios:
		var b := Button.new()
		b.text = String(name).replace("_", " ").capitalize()
		b.icon = _icon(name, true)
		b.custom_minimum_size = Vector2(170, 44)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.focus_mode = Control.FOCUS_NONE
		b.add_theme_color_override("font_color", Dar.VIOLET)
		b.add_theme_stylebox_override("normal", _tile_style(Dar.RAISED, Dar.LINE))
		b.add_theme_stylebox_override("hover", _tile_style(Dar.HOVER, Dar.VIOLET))
		b.add_theme_stylebox_override("pressed", _tile_style(Dar.HOVER, Dar.VIOLET))
		b.pressed.connect(_send.bind("SYS", "RUN_SCENARIO", name))
		row.add_child(b)


func _show_device(id: String) -> void:
	var d := IoT.device_info(id)
	if d.is_empty():
		return
	_clear()
	_device_id = id
	_title.text = d["name"]
	_back.visible = true
	_result.text = ""
	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 10)
	_body.add_child(head)
	var ic := TextureRect.new()
	ic.texture = _icon(id, IoT.online.get(id, false))
	ic.stretch_mode = TextureRect.STRETCH_KEEP_CENTERED
	head.add_child(ic)
	var tag := Label.new()
	tag.text = "%s  ·  %s  ·  protocol %s" % [id, String(d.get("room", "-")).capitalize(), d.get("version", "v1")]
	tag.add_theme_color_override("font_color", Dar.FAINT)
	tag.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(tag)
	_pill = Label.new()
	head.add_child(_pill)
	_summary = Label.new()
	_summary.add_theme_font_size_override("font_size", 24)
	_body.add_child(_summary)
	_state_label = Label.new()
	_state_label.add_theme_font_size_override("font_size", 14)
	_state_label.add_theme_color_override("font_color", Dar.MUTED)
	_body.add_child(_state_label)
	_refresh_state()
	_body.add_child(HSeparator.new())
	for cmd in d["commands"]:
		_body.add_child(_command_row(id, cmd))


## One row: [label] [inputs...] [Send]
func _command_row(id: String, cmd: Dictionary) -> Control:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	var inputs: Array = []
	var params: Array = cmd.get("params", [])
	if params.is_empty():
		var b := Button.new()
		b.text = cmd.get("label", cmd["cmd"])
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.custom_minimum_size.y = 40
		b.focus_mode = Control.FOCUS_NONE
		b.pressed.connect(func(): _send(id, cmd["cmd"], ""))
		row.add_child(b)
		return row
	var l := Label.new()
	l.text = cmd.get("label", cmd["cmd"])
	l.custom_minimum_size.x = 110
	l.clip_text = true
	row.add_child(l)
	for p in params:
		if p["type"] == "int":
			var sb := SpinBox.new()
			sb.min_value = p["min"]
			sb.max_value = p["max"]
			sb.value = p["default"]
			sb.suffix = p.get("unit", "")
			sb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			row.add_child(sb)
			inputs.append(sb)
		else:
			var ob := OptionButton.new()
			for o in p["options"]:
				ob.add_item(o)
			var want: String = _room if (p["name"] == "room" and _room != "") else str(p.get("default", ""))
			var idx: int = p["options"].find(want)
			ob.select(max(idx, 0))
			ob.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			ob.focus_mode = Control.FOCUS_NONE
			row.add_child(ob)
			inputs.append(ob)
	var send := Button.new()
	send.text = "SEND"
	send.focus_mode = Control.FOCUS_NONE
	send.add_theme_color_override("font_color", Dar.BG)
	send.add_theme_color_override("font_hover_color", Dar.BG)
	send.add_theme_color_override("font_pressed_color", Dar.BG)
	send.add_theme_stylebox_override("normal", _flat(Dar.CYAN, Dar.CYAN, 8))
	send.add_theme_stylebox_override("hover", _flat(Dar.CYAN.lightened(0.2), Dar.CYAN, 8))
	send.add_theme_stylebox_override("pressed", _flat(Dar.TEAL, Dar.CYAN, 8))
	send.pressed.connect(func():
		var values := PackedStringArray()
		for w in inputs:
			if w is SpinBox:
				values.append(str(int(w.value)))
			else:
				values.append(w.get_item_text(w.selected))
		_send(id, cmd["cmd"], ",".join(values)))
	row.add_child(send)
	return row


func _send(device: String, command: String, params: String) -> void:
	var id := IoT.send_command(device, command, params)
	_my_ids[id] = true
	var body := device + ":" + command + ((":" + params) if params != "" else "")
	_result.text = "→ CMD|%d|%s" % [id, body]
	_result.modulate = Dar.CYAN


func _on_result(id: int, ok: bool, device: String, code: String, detail: String) -> void:
	if not _my_ids.has(id):
		return
	_my_ids.erase(id)
	var short := detail if detail.length() < 60 else detail.substr(0, 57) + "..."
	_result.text = "%s  %s|%d|%s:%s:%s" % ["✓" if ok else "✗", "ACK" if ok else "ERR", id, device, code, short]
	_result.modulate = Dar.GREEN if ok else Dar.RED


func _on_state(device: String, _s: Dictionary) -> void:
	if not is_open:
		return
	if device == _device_id:
		_refresh_state()
	if _tiles.has(device):
		_refresh_tile(device)


func _refresh_state() -> void:
	if _state_label == null:
		return
	var online: bool = IoT.online.get(_device_id, false)
	_pill.text = "  ONLINE  " if online else "  OFFLINE  "
	_pill.add_theme_color_override("font_color", Dar.GREEN if online else Dar.RED)
	_pill.add_theme_stylebox_override("normal", _flat(Color(Dar.GREEN if online else Dar.RED, 0.12), Dar.GREEN if online else Dar.RED, 10))
	if not online:
		_summary.text = "offline"
		_summary.add_theme_color_override("font_color", Dar.OFF)
		_state_label.text = "no state from the central app"
		return
	var st: Dictionary = IoT.states.get(_device_id, {})
	var sm: Array = Dar.summary(_device_id, st)
	_summary.text = sm[0]
	_summary.add_theme_color_override("font_color", sm[1])
	var lines := PackedStringArray()
	var keys := st.keys()
	keys.sort()
	for k in keys:
		lines.append("%s = %s" % [k, st[k]])
	_state_label.text = "\n".join(lines)


func _refresh_tile(id: String) -> void:
	var d := IoT.device_info(id)
	var st: Dictionary = IoT.states.get(id, {})
	var online: bool = IoT.online.get(id, false)
	var sm: Array = Dar.summary(id, st) if online else ["offline", Dar.OFF]
	var b: Button = _tiles[id]
	var title: String = d["name"].replace("Smart ", "")
	b.text = "%s\n%s" % [title.left(1).to_upper() + title.substr(1), sm[0]]
	b.icon = _icon(id, online)
	b.add_theme_color_override("font_color", sm[1] if online else Dar.OFF)
	b.add_theme_color_override("font_hover_color", Dar.TEXT)


func _update_status() -> void:
	_status.text = ("● online  " if IoT.is_connected_to_app() else "● offline  ") + Time.get_time_string_from_system().substr(0, 5)
	_status.modulate = Dar.GREEN if IoT.is_connected_to_app() else Dar.RED


# ---------------------------------------------------------------- build ---

func _tile_style(bg: Color, border: Color) -> StyleBoxFlat:
	var s := _flat(bg, border, 12)
	s.set_content_margin_all(10)
	return s


func _flat(bg: Color, border: Color, radius := 8) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(1)
	s.set_corner_radius_all(radius)
	s.content_margin_left = 10
	s.content_margin_right = 10
	s.content_margin_top = 6
	s.content_margin_bottom = 6
	return s


## The device / scenario icons of the central app (smart_ui/assets).
var _icons := {}
func _icon(name: String, on: bool) -> Texture2D:
	var key := "%s_%s" % [name, "on" if on else "dim"]
	if not _icons.has(key):
		var path := "res://assets/ui/i24_%s.png" % key
		if not ResourceLoader.exists(path):
			path = "res://assets/ui/i24_device_%s.png" % ("on" if on else "dim")
		_icons[key] = load(path)
	return _icons[key]


## DAR look for every control inside the phone.
func _dar_theme() -> Theme:
	var th := Theme.new()
	th.default_font_size = 15
	th.set_color("font_color", "Label", Dar.TEXT)
	th.set_color("font_color", "Button", Dar.TEXT)
	th.set_color("font_hover_color", "Button", Dar.CYAN)
	th.set_color("font_pressed_color", "Button", Dar.CYAN)
	th.set_stylebox("normal", "Button", _flat(Dar.RAISED, Dar.LINE))
	th.set_stylebox("hover", "Button", _flat(Dar.HOVER, Dar.CYAN))
	th.set_stylebox("pressed", "Button", _flat(Dar.HOVER, Dar.CYAN))
	th.set_stylebox("focus", "Button", StyleBoxEmpty.new())
	th.set_stylebox("normal", "LineEdit", _flat(Dar.SURFACE, Dar.LINE))
	th.set_stylebox("focus", "LineEdit", _flat(Dar.SURFACE, Dar.CYAN))
	th.set_color("font_color", "LineEdit", Dar.TEXT)
	th.set_stylebox("normal", "OptionButton", _flat(Dar.SURFACE, Dar.LINE))
	th.set_stylebox("hover", "OptionButton", _flat(Dar.HOVER, Dar.CYAN))
	th.set_stylebox("pressed", "OptionButton", _flat(Dar.HOVER, Dar.CYAN))
	th.set_color("font_color", "OptionButton", Dar.TEXT)
	th.set_stylebox("panel", "PopupMenu", _flat(Dar.SURFACE, Dar.LINE))
	th.set_color("font_color", "PopupMenu", Dar.TEXT)
	th.set_color("font_hover_color", "PopupMenu", Dar.CYAN)
	th.set_stylebox("hover", "PopupMenu", _flat(Dar.HOVER, Dar.HOVER))
	var sep := StyleBoxLine.new()
	sep.color = Dar.LINE
	th.set_stylebox("separator", "HSeparator", sep)
	return th


func _build() -> void:
	_root = PanelContainer.new()
	_root.custom_minimum_size = Vector2(W, H)
	var frame := StyleBoxFlat.new()
	frame.bg_color = Color(Dar.BG, 0.97)
	frame.border_color = Color("#1b2a47")
	frame.set_border_width_all(10)
	frame.set_corner_radius_all(42)
	frame.set_content_margin_all(22)
	frame.shadow_color = Color(0, 0, 0, 0.6)
	frame.shadow_size = 20
	_root.add_theme_stylebox_override("panel", frame)
	_root.theme = _dar_theme()
	add_child(_root)

	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	_root.add_child(box)

	var top := HBoxContainer.new()
	box.add_child(top)
	_back = Button.new()
	_back.text = "‹ Back"
	_back.flat = true
	_back.focus_mode = Control.FOCUS_NONE
	_back.pressed.connect(_show_home)
	top.add_child(_back)
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(spacer)
	var logo := TextureRect.new()
	logo.texture = load("res://assets/ui/logo.png")
	logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	logo.custom_minimum_size = Vector2(28, 28)
	top.add_child(logo)
	_status = Label.new()
	top.add_child(_status)

	_title = Label.new()
	_title.add_theme_font_size_override("font_size", 28)
	box.add_child(_title)

	_scroll = ScrollContainer.new()
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	box.add_child(_scroll)
	_body = VBoxContainer.new()
	_body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_body.add_theme_constant_override("separation", 8)
	_scroll.add_child(_body)

	_result = Label.new()
	_result.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_result.custom_minimum_size = Vector2(W - 60, 48)
	_result.add_theme_font_size_override("font_size", 13)
	box.add_child(_result)

	var hint := Label.new()
	hint.text = "Tab / Esc to put the phone away"
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.add_theme_color_override("font_color", Dar.FAINT)
	box.add_child(hint)

	_root.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_root.grow_vertical = Control.GROW_DIRECTION_BOTH
	_root.set_anchors_and_offsets_preset(Control.PRESET_CENTER_RIGHT, Control.PRESET_MODE_MINSIZE, 60)
