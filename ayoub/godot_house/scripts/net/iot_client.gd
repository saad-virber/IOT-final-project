## IoT client (autoload "IoT").
##
## Godot is ONE MORE TCP CLIENT of our Python central app, exactly like the
## AC or the lock. It registers as VIEW3D, then:
##   - receives EVT lines (STATE / ONLINE / OFFLINE / UNLOCKED / DONE ...)
##     and turns them into Godot signals the 3D devices listen to;
##   - sends CMD lines when the player presses a button, and matches the
##     ACK / ERR reply to the command by its ID.
##
## Everything runs in the main thread: _process() polls the socket every
## frame (non-blocking), so no threads and no locks are needed here.
extends Node

signal connection_changed(connected: bool)
signal line_logged(direction: String, line: String)  ## "OUT", "IN", "INFO"
signal device_state(device: String, state: Dictionary)
signal device_event(device: String, event: String, params: String)
signal device_online(device: String, online: bool)
signal command_result(id: int, ok: bool, device: String, code: String, detail: String)

const RECONNECT_EVERY := 2.0   ## seconds between reconnect attempts
const CONNECT_TIMEOUT := 3.0   ## give up a connect attempt after this
const PING_EVERY := 5.0        ## heartbeat
const SILENCE_LIMIT := 15.0    ## no traffic for 15 s = server is gone
const CMD_TIMEOUT := 3.0       ## no ACK/ERR in 3 s = E_TIMEOUT
const MAX_BUFFER := 8192

var host := "127.0.0.1"
var port := 5000
var client_name := "VIEW3D"

var catalog: Array = []  ## devices and their commands, from shared/device_catalog.json
var scenarios: Array = []
var states := {}   ## device -> last known state Dictionary
var online := {}   ## device -> bool

var _peer := StreamPeerTCP.new()
var _buffer := PackedByteArray()
var _connected := false
var _next_id := 1
var _pending := {}  ## id -> {"device", "body", "t"}
var _retry_in := 0.0
var _connecting_for := 0.0
var _ping_in := PING_EVERY
var _silence := 0.0


func _ready() -> void:
	# Optional: godot -- --host=192.168.1.20 --port=5000
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--host="):
			host = arg.get_slice("=", 1)
		elif arg.begins_with("--port="):
			port = arg.get_slice("=", 1).to_int()
	_load_catalog()
	# connection news also goes to the Output panel / terminal
	line_logged.connect(func(d: String, l: String): if d == "INFO": print("[IoT] ", l))
	_start_connect()


func is_connected_to_app() -> bool:
	return _connected


## Send CMD|id|DEVICE:COMMAND:PARAMS and return the id.
func send_command(device: String, command: String, params: String = "") -> int:
	var id := _next_id
	_next_id += 1
	var line := Protocol.build("CMD", id, device, command, params)
	if not _connected:
		line_logged.emit("INFO", "not connected, cannot send " + line)
		command_result.emit(id, false, device.to_upper(), "E_OFFLINE", "not connected to app")
		return id
	_pending[id] = {"device": device.to_upper(), "body": line, "t": 0.0}
	_send_line(line)
	return id


## Send a raw body typed by the user, e.g. "AC:SET_TEMP:99".
func send_body(body: String) -> int:
	var b := body.strip_edges().split(":", true, 2)
	if b.size() < 2:
		line_logged.emit("INFO", "write it as DEVICE:COMMAND[:PARAMS]")
		return -1
	return send_command(b[0], b[1], b[2] if b.size() == 3 else "")


## The same JSON file is read by the mock server test and the Tkinter
## remote, so every UI shows exactly the same devices and commands.
func _load_catalog() -> void:
	var f := FileAccess.open("res://shared/device_catalog.json", FileAccess.READ)
	if f == null:
		push_warning("device_catalog.json not found")
		return
	var data = JSON.parse_string(f.get_as_text())
	if data is Dictionary:
		catalog = data.get("devices", [])
		scenarios = data.get("scenarios", [])


func device_info(id: String) -> Dictionary:
	for d in catalog:
		if d["id"] == id:
			return d
	return {}


# ---------------------------------------------------------------- socket ---

func _start_connect() -> void:
	_peer = StreamPeerTCP.new()
	_buffer.clear()
	_connecting_for = 0.0
	var err := _peer.connect_to_host(host, port)
	if err != OK:
		line_logged.emit("INFO", "connect_to_host failed (%s)" % error_string(err))
	_retry_in = RECONNECT_EVERY


func _process(delta: float) -> void:
	_peer.poll()
	match _peer.get_status():
		StreamPeerTCP.STATUS_CONNECTED:
			if not _connected:
				_on_connected()
			_silence += delta
			_read_lines()
			_ping_in -= delta
			if _ping_in <= 0.0:
				_ping_in = PING_EVERY
				_send_line(Protocol.build("PING", 0, "SYS", "PING"))
			if _silence > SILENCE_LIMIT:
				line_logged.emit("INFO", "no traffic for %d s, dropping connection" % SILENCE_LIMIT)
				_peer.disconnect_from_host()
				_on_disconnected()
		StreamPeerTCP.STATUS_CONNECTING:
			_connecting_for += delta
			if _connecting_for > CONNECT_TIMEOUT:
				_peer.disconnect_from_host()
		_:  # STATUS_NONE or STATUS_ERROR
			if _connected:
				_on_disconnected()
			_retry_in -= delta
			if _retry_in <= 0.0:
				_start_connect()
	_check_timeouts(delta)


func _on_connected() -> void:
	_connected = true
	_silence = 0.0
	_ping_in = PING_EVERY
	line_logged.emit("INFO", "connected to %s:%d" % [host, port])
	connection_changed.emit(true)
	# Register, like every device does. The app answers ACK|0|VIEW3D:OK:...
	_send_line(Protocol.build("HELLO", 0, client_name, "REGISTER", "v1"))


func _on_disconnected() -> void:
	_connected = false
	line_logged.emit("INFO", "disconnected, retrying every %d s" % RECONNECT_EVERY)
	connection_changed.emit(false)
	for dev in online.keys():
		online[dev] = false
		device_online.emit(dev, false)
	for id in _pending.keys():
		command_result.emit(id, false, _pending[id]["device"], "E_OFFLINE", "connection lost")
	_pending.clear()
	_retry_in = RECONNECT_EVERY


func _send_line(line: String) -> void:
	line_logged.emit("OUT", line)
	_peer.put_data((line + "\n").to_utf8_buffer())


## TCP is a byte stream: one recv can hold half a message or three
## messages. We keep a buffer and cut it at every "\n".
func _read_lines() -> void:
	var n := _peer.get_available_bytes()
	if n <= 0:
		return
	var res: Array = _peer.get_partial_data(n)
	if res[0] != OK:
		return
	_buffer.append_array(res[1])
	_silence = 0.0
	var nl := _buffer.find(10)  # 10 = "\n"
	while nl != -1:
		var line := _buffer.slice(0, nl).get_string_from_utf8()
		_buffer = _buffer.slice(nl + 1)
		if not line.strip_edges().is_empty():
			_handle_line(line)
		nl = _buffer.find(10)
	if _buffer.size() > MAX_BUFFER:
		line_logged.emit("INFO", "buffer overflow without newline, cleared")
		_buffer.clear()


func _handle_line(line: String) -> void:
	line_logged.emit("IN", line)
	var m := Protocol.parse(line)
	if not m["ok"]:
		line_logged.emit("INFO", "bad line (%s)" % m["detail"])
		return
	var device: String = m["device"]
	var command: String = m["command"]
	var params: String = m["params"]
	var id: int = m["id"]
	match m["kind"]:
		"PING":
			_send_line(Protocol.build("PONG", 0, "SYS", "PONG"))
		"PONG":
			pass
		"EVT":
			_handle_event(device, command, params)
		"ACK", "ERR":
			if id == 0:
				return  # reply to HELLO
			var ok: bool = m["kind"] == "ACK"
			if ok and params.contains("="):
				_merge_state(device, Protocol.parse_kv(params))
			if _pending.has(id):
				_pending.erase(id)
				command_result.emit(id, ok, device, command, params)
		_:
			pass


func _handle_event(device: String, event: String, params: String) -> void:
	match event:
		"STATE":
			if not online.get(device, false):
				online[device] = true
				device_online.emit(device, true)
			_merge_state(device, Protocol.parse_kv(params))
		"ONLINE":
			online[device] = true
			device_online.emit(device, true)
		"OFFLINE":
			online[device] = false
			device_online.emit(device, false)
		_:
			device_event.emit(device, event, params)


func _merge_state(device: String, kv: Dictionary) -> void:
	if not states.has(device):
		states[device] = {}
	states[device].merge(kv, true)
	device_state.emit(device, states[device])


func _check_timeouts(delta: float) -> void:
	for id in _pending.keys():
		_pending[id]["t"] += delta
		if _pending[id]["t"] > CMD_TIMEOUT:
			var dev: String = _pending[id]["device"]
			_pending.erase(id)
			line_logged.emit("INFO", "command %d timed out (E_TIMEOUT)" % id)
			command_result.emit(id, false, dev, "E_TIMEOUT", "no reply in 3 s")
