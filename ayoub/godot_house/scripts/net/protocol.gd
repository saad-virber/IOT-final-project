## Protocol v1 helpers: build and parse one line.
##
## A line on the wire looks like:   KIND|ID|DEVICE:COMMAND:PARAMS
##   CMD|17|AC:SET_TEMP:25     ->  app asks the AC to set 25 degrees
##   ACK|17|AC:OK:temp=25      ->  the AC says "done", same ID 17
##   EVT|0|LOCK:UNLOCKED:source=APP  -> something happened on its own
## Every line ends with "\n". That newline is how the receiver knows
## where one message stops (the "sticky packets" problem of TCP).
class_name Protocol
extends RefCounted

const MAX_LEN := 1024
const KINDS := ["HELLO", "CMD", "ACK", "ERR", "EVT", "PING", "PONG"]


## Build one line (without the "\n").
static func build(kind: String, id: int, device: String, command: String, params: String = "") -> String:
	var body := device.to_upper() + ":" + command.to_upper()
	if params != "":
		body += ":" + params
	return "%s|%d|%s" % [kind.to_upper(), id, body]


## Parse one line. Returns a Dictionary:
##   {"ok": true, "kind", "id", "device", "command", "params"}
##   {"ok": false, "error": "E_FORMAT", "detail": "..."}
static func parse(line: String) -> Dictionary:
	line = line.strip_edges()
	if line.is_empty():
		return _fail("empty line")
	if line.length() > MAX_LEN:
		return _fail("line longer than %d" % MAX_LEN)

	# 1) KIND | ID | BODY  -> exactly 3 parts
	var parts := line.split("|")
	if parts.size() != 3:
		return _fail("need 3 parts separated by |")
	var kind := parts[0].strip_edges().to_upper()
	if not kind in KINDS:
		return _fail("unknown kind " + kind)
	if not parts[1].strip_edges().is_valid_int():
		return _fail("ID must be an integer")

	# 2) BODY = DEVICE : COMMAND : PARAMS   (split at most 2 times,
	#    so an error text may itself contain ':')
	var body := parts[2].split(":", true, 2)
	if body.size() < 2:
		return _fail("body must be DEVICE:COMMAND[:PARAMS]")
	return {
		"ok": true,
		"kind": kind,
		"id": parts[1].strip_edges().to_int(),
		"device": body[0].strip_edges().to_upper(),
		"command": body[1].strip_edges().to_upper(),
		"params": body[2].strip_edges() if body.size() == 3 else "",
	}


## "power=ON,temp=24"  ->  {"power": "ON", "temp": "24"}
## Keys are lower-cased so "Temp" and "temp" are the same.
static func parse_kv(params: String) -> Dictionary:
	var out := {}
	for pair in params.split(",", false):
		var kv := pair.split("=", true, 1)
		if kv.size() == 2:
			out[kv[0].strip_edges().to_lower()] = kv[1].strip_edges()
	return out


static func _fail(detail: String) -> Dictionary:
	return {"ok": false, "error": "E_FORMAT", "detail": detail}
