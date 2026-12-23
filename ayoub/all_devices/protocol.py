"""protocol.py - Smart Home protocol v1 (reference implementation).

Every program in the project (central app, devices, Godot, remote) speaks
this exact format. This file is the ONE place where the format is coded in
Python, so all our programs build and parse lines the same way.

    One message = one UTF-8 text line ending with "\\n":

        KIND|ID|DEVICE:COMMAND:PARAMS

    KIND     HELLO, CMD, ACK, ERR, EVT, PING, PONG
    ID       integer. A CMD gets a new ID; its ACK/ERR reply carries the
             same ID. Messages that answer nothing (EVT, PING...) use 0.
    DEVICE   AC, LIGHT, LOCK ... or SYS (the central app itself)
    COMMAND  ON, SET_TEMP, OK (in an ACK), E_RANGE (in an ERR), STATE...
    PARAMS   optional. Several values are joined with ","
             e.g. SET_BRIGHTNESS:LIVING,70  or  power=ON,temp=24

    Examples
        HELLO|0|LOCK:REGISTER:v1          a device says who it is
        CMD|7|AC:SET_TEMP:25              please do this (id 7)
        ACK|7|AC:OK:power=ON,temp=25      done (same id 7) + new state
        ERR|8|AC:E_RANGE:temp must be 16-30
        EVT|0|LOCK:UNLOCKED:source=KEYPAD something happened by itself
        PING|0|SYS:PING  ->  PONG|0|SYS:PONG

Only the Python standard library is used.
"""

import json
import os
from collections import namedtuple

VERSION = "v1"
TCP_PORT = 5000            # central app listens here (TCP)
DISCOVERY_PORT = 5001      # central app answers "where are you?" here (UDP)
ENCODING = "utf-8"
MAX_LINE = 1024            # longer lines are rejected (protects the server)
MAX_BUFFER = 8192          # never keep more than this many unread bytes

PING_EVERY = 5.0           # seconds between heartbeats
SILENCE_LIMIT = 15.0       # no message for this long = the other side is dead
CMD_TIMEOUT = 3.0          # no ACK/ERR in 3 s = E_TIMEOUT
RECONNECT_EVERY = 2.0      # a device retries the connection every 2 s

KINDS = ("HELLO", "CMD", "ACK", "ERR", "EVT", "PING", "PONG")

# Error codes (the COMMAND part of an ERR line). Same list as the spec.
ERRORS = {
    "E_FORMAT": "the line does not follow KIND|ID|DEVICE:COMMAND:PARAMS",
    "E_UNKNOWN_DEVICE": "no such device in the catalog",
    "E_OFFLINE": "the device exists but is not connected",
    "E_UNKNOWN_CMD": "the device has no such command",
    "E_BAD_PARAM": "parameter missing, not a number or not an allowed value",
    "E_RANGE": "number outside the allowed range",
    "E_STATE": "command not possible in the current state",
    "E_TIMEOUT": "the device did not answer within 3 seconds",
    "E_AUTH": "wrong PIN / not allowed",
}

# A parsed line. Using a namedtuple lets us write msg.kind, msg.device ...
Message = namedtuple("Message", "kind id device command params")


class ProtocolError(ValueError):
    """Raised by parse() when a line is not valid protocol v1."""


class DeviceError(Exception):
    """Raised by a device when a command fails. Becomes an ERR line.

    Example: raise DeviceError("E_RANGE", "temp must be 16-30")
    """

    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


# --------------------------------------------------------------- build ----

def build(kind, msg_id, device, command, params=""):
    """Make one protocol line (WITHOUT the final newline).

    >>> build("CMD", 7, "AC", "SET_TEMP", 25)
    'CMD|7|AC:SET_TEMP:25'
    """
    body = f"{device}:{command}"
    # "|" and newlines would break the line format, so they can never
    # appear inside PARAMS (an error text like "need KIND|ID|BODY" included)
    params = str(params).replace("|", "/").replace("\n", " ").replace("\r", " ")
    if params != "":
        body += ":" + params
    return f"{kind}|{int(msg_id)}|{body}"


def encode(line):
    """Text line -> bytes ready for sock.sendall() (adds the newline)."""
    return (line + "\n").encode(ENCODING)


# --------------------------------------------------------------- parse ----

def parse(line):
    """Turn one text line into a Message, or raise ProtocolError.

    Rules (the spec, section 3):
      1. strip spaces/newline; empty or longer than MAX_LINE -> error
      2. split on "|" -> exactly 3 parts (KIND, ID, BODY)
      3. KIND must be one of KINDS, ID must be an integer >= 0
      4. split BODY on ":" at most 2 times -> DEVICE, COMMAND, [PARAMS]
         (maxsplit=2 so PARAMS may itself contain ":" e.g. a time 10:30)
      5. DEVICE and COMMAND are upper-cased, PARAMS is kept as typed
    """
    line = line.strip()
    if not line:
        raise ProtocolError("empty line")
    if len(line) > MAX_LINE:
        raise ProtocolError(f"line longer than {MAX_LINE} characters")

    parts = line.split("|")
    if len(parts) != 3:
        raise ProtocolError("need exactly KIND|ID|BODY")
    kind, raw_id, body = (p.strip() for p in parts)

    kind = kind.upper()
    if kind not in KINDS:
        raise ProtocolError(f"unknown kind '{kind}'")
    if not raw_id.isdigit():
        raise ProtocolError(f"ID must be a whole number, got '{raw_id}'")

    fields = body.split(":", 2)
    if len(fields) < 2 or not fields[0].strip() or not fields[1].strip():
        raise ProtocolError("body must be DEVICE:COMMAND[:PARAMS]")
    device = fields[0].strip().upper()
    command = fields[1].strip().upper()
    params = fields[2].strip() if len(fields) == 3 else ""
    return Message(kind, int(raw_id), device, command, params)


def parse_body(body):
    """Parse just 'DEVICE:COMMAND:PARAMS' (what a user types / a scenario step)."""
    return parse("CMD|0|" + body)


# ------------------------------------------------------- params helpers ----

def split_params(params):
    """'LIVING, 70' -> ['LIVING', '70'];  '' -> []"""
    return [p.strip() for p in params.split(",")] if params.strip() else []


def kv_encode(state):
    """{'power': 'ON', 'temp': 24} -> 'power=ON,temp=24' (order kept)."""
    return ",".join(f"{k}={v}" for k, v in state.items())


def kv_decode(text):
    """'power=ON,temp=24' -> {'power': 'ON', 'temp': '24'} (values stay strings)."""
    out = {}
    for item in split_params(text):
        if "=" in item:
            key, value = item.split("=", 1)
            out[key.strip()] = value.strip()
    return out


def need_int(value, lo, hi, name):
    """Check a number parameter. Returns an int or raises DeviceError.

    missing / not a number -> E_BAD_PARAM,  outside lo..hi -> E_RANGE
    """
    value = str(value).strip()
    if value == "":
        raise DeviceError("E_BAD_PARAM", f"{name} missing")
    try:
        number = int(value)
    except ValueError:
        raise DeviceError("E_BAD_PARAM", f"{name} must be a number") from None
    if not lo <= number <= hi:
        raise DeviceError("E_RANGE", f"{name} must be {lo}-{hi}")
    return number


def need_choice(value, choices, name):
    """Check a parameter that must be one word from a list."""
    value = str(value).strip().upper()
    if value not in choices:
        raise DeviceError("E_BAD_PARAM", f"{name} must be one of {'/'.join(choices)}")
    return value


# ------------------------------------------------- the "sticky packet" fix --

class LineBuffer:
    """Cut a TCP byte stream into lines.

    TCP is a STREAM, not messages: one recv() may return half a line, or
    three lines glued together ("sticky packets", first PDF of the course).
    We keep the bytes in a buffer and only take out complete lines.

        buf = LineBuffer()
        for line in buf.feed(sock.recv(4096)):
            handle(line)
    """

    def __init__(self):
        self._data = b""

    def feed(self, chunk):
        """Add received bytes, return the list of complete lines (text)."""
        self._data += chunk
        lines = []
        while b"\n" in self._data:
            raw, self._data = self._data.split(b"\n", 1)
            text = raw.decode(ENCODING, "replace").strip()
            if text:
                lines.append(text)
        if len(self._data) > MAX_BUFFER:   # a client that never sends "\n"
            self._data = b""
        return lines


# -------------------------------------------------------------- catalog ----

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG_PATH = os.path.join(HERE, "shared", "device_catalog.json")
if not os.path.exists(CATALOG_PATH):     # in the Godot project it is one folder up
    CATALOG_PATH = os.path.join(HERE, "..", "shared", "device_catalog.json")


def load_catalog(path=CATALOG_PATH):
    """Read shared/device_catalog.json (the same file Godot reads).

    Returns {device_id: entry}. Each entry has name, room, color,
    commands (with params min/max/options) and state keys.
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return {d["id"]: d for d in data["devices"]}


def check_against_catalog(catalog, device, command, params):
    """Validate a command with the catalog BEFORE sending it to a device.

    Raises DeviceError (E_UNKNOWN_DEVICE / E_UNKNOWN_CMD / E_BAD_PARAM /
    E_RANGE). The device checks again on its side: never trust the network.
    """
    if device not in catalog:
        raise DeviceError("E_UNKNOWN_DEVICE", f"no device {device}")
    spec = next((c for c in catalog[device]["commands"] if c["cmd"] == command), None)
    if spec is None:
        raise DeviceError("E_UNKNOWN_CMD", f"{device} has no command {command}")
    wanted = spec.get("params", [])
    given = split_params(params)
    if len(given) > len(wanted):
        raise DeviceError("E_BAD_PARAM", f"{command} takes {len(wanted)} parameter(s)")
    # Check the values that ARE given. A missing value is left to the device:
    # some devices have a default (WASHER:START alone = COTTON), others
    # answer E_BAD_PARAM themselves.
    for i, p in enumerate(wanted[:len(given)]):
        if p["type"] == "int":
            need_int(given[i], p["min"], p["max"], p["name"])
        elif p["type"] == "choice":
            need_choice(given[i], p["options"], p["name"])
