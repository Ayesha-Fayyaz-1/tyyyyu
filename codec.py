"""Marshalling: object -> bytes. Unmarshalling: bytes -> object."""
import json, math, struct
import xml.etree.ElementTree as ET

FORMATS = ("json", "xml", "binary")
HEADER = ">IdH"  # big-endian: roll (4 bytes), marks (8), name length (2)

def validate(data):
    try:
        roll, name, marks = int(data["roll"]), str(data["name"]).strip(), float(data["marks"])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ValueError("Send roll (integer), name (text) and marks (number)")
    if not 0 < roll < 2**32:
        raise ValueError("roll must be a positive 32-bit integer")
    if not name or len(name) > 100 or not name.isprintable():
        raise ValueError("name must be 1 to 100 printable characters")
    if not (math.isfinite(marks) and 0 <= marks <= 100):
        raise ValueError("marks must be between 0 and 100")
    return {"roll": roll, "name": name, "marks": marks}

def marshal(record, fmt):
    if fmt == "json":
        return json.dumps(record).encode()
    if fmt == "xml":
        root = ET.Element("student")
        for key, value in record.items():
            ET.SubElement(root, key).text = str(value)
        return ET.tostring(root)
    name = record["name"].encode()
    return struct.pack(HEADER, record["roll"], record["marks"], len(name)) + name

def unmarshal(raw, fmt):
    try:
        if fmt == "json":
            data = json.loads(raw.decode())
        elif fmt == "xml":
            if b"<!" in raw or b"\x00" in raw:
                raise ValueError
            data = {child.tag: child.text for child in ET.fromstring(raw.decode())}
        else:
            size = struct.calcsize(HEADER)
            roll, marks, length = struct.unpack(HEADER, raw[:size])
            if len(raw) != size + length:
                raise ValueError
            data = {"roll": roll, "marks": marks, "name": raw[size:].decode()}
    except Exception:
        raise ValueError(f"These bytes are not valid {fmt}")
    return validate(data)
