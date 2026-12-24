## Base class for every 3D device.
##
## A device in the 3D house does NOT decide anything by itself. It only
## shows what the central app tells it:
##   EVT|0|AC:STATE:power=ON,temp=24  ->  state = {...}  ->  _apply_state()
## and it asks the app to do things through IoT.send_command().
## So the 3D view, the Tkinter devices and the dashboard always agree.
class_name SmartDevice
extends Node3D

## Protocol name of the device: AC, LIGHT, PURIFIER, VACUUM, WASHER, LOCK
@export var device_id := "AC"
@export var display_name := "Smart device"
## Buttons shown in the panel. "{room}" is replaced by the room you look at.
@export var quick_commands: PackedStringArray = []
## Where the DAR name plate floats (local position). Same words as on
## the central app's plan, e.g. "AC  24°C cooling".
@export var tag_offset := Vector3(0, 1.0, 0)
@export var show_tag := true

var state := {}
var is_online := false


func _ready() -> void:
	IoT.device_state.connect(_on_device_state)
	IoT.device_event.connect(_on_device_event)
	IoT.device_online.connect(_on_device_online)
	if IoT.states.has(device_id):
		state = IoT.states[device_id]
	is_online = IoT.online.get(device_id, false)
	if show_tag:
		_make_tag()
	_refresh()


func _on_device_state(device: String, new_state: Dictionary) -> void:
	if device == device_id:
		state = new_state
		_refresh()


func _on_device_event(device: String, event: String, params: String) -> void:
	if device == device_id:
		_on_event(event, Protocol.parse_kv(params), params)


func _on_device_online(device: String, online: bool) -> void:
	if device == device_id:
		is_online = online
		_refresh()


func _refresh() -> void:
	_apply_state()
	_update_tag()


var _tag: Label3D


## The name plate: a label that always faces the camera.
func _make_tag() -> void:
	_tag = Label3D.new()
	_tag.name = "Tag"
	_tag.position = tag_offset
	_tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_tag.font_size = 44
	_tag.pixel_size = 0.003
	_tag.add_to_group("dar_plates")
	_tag.outline_size = 16
	_tag.outline_modulate = Dar.BG
	_tag.visibility_range_end = 11.0
	_tag.visibility_range_begin = 1.6   # hide when the camera is right next to it
	_tag.fixed_size = false
	add_child(_tag)


func _update_tag() -> void:
	if _tag == null:
		return
	if not is_online:
		_tag.text = "%s  offline" % device_id
		_tag.modulate = Dar.OFF
		return
	var sm: Array = Dar.summary(device_id, state)
	_tag.text = "%s  %s" % [device_id, sm[0]]
	_tag.modulate = sm[1]


## Read a state value with a default.
func s(key: String, default: String = "") -> String:
	return str(state.get(key, default))


## Text for the panel: one "key = value" per line.
func describe_state() -> String:
	if not is_online:
		return "OFFLINE (no data from the central app)"
	var lines := PackedStringArray()
	var keys := state.keys()
	keys.sort()
	for k in keys:
		lines.append("%s = %s" % [k, state[k]])
	return "\n".join(lines)


## Override: update meshes, lights, labels from `state`.
func _apply_state() -> void:
	pass


## Override: react to a one-off event (UNLOCKED, DONE, ALARM...).
func _on_event(_event: String, _kv: Dictionary, _raw: String) -> void:
	pass


# Small helpers shared by devices ----------------------------------------

func set_emission(mesh_node: Node, color: Color, energy: float = 2.0) -> void:
	if mesh_node == null:
		return
	var mat: StandardMaterial3D = mesh_node.get("material")
	if mat == null:
		return
	mat.albedo_color = color.darkened(0.3)
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = energy
