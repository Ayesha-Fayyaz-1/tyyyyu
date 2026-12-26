import os, sqlite3, tempfile
from flask import Flask, jsonify, request
import codec

app = Flask(__name__, static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
DB = os.environ.get("DB_PATH", os.path.join(tempfile.gettempdir(), "records.db"))

def query(sql, args=()):
    con = sqlite3.connect(DB)
    try:
        with con:
            cur = con.execute(sql, args)
            return cur.fetchall(), cur.rowcount
    finally:
        con.close()

query("CREATE TABLE IF NOT EXISTS records(roll INTEGER PRIMARY KEY, data BLOB NOT NULL)")

def error(message, code=400):
    return jsonify(error=message), code

def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Send a JSON object")
    return data

def format_of(data):
    if data.get("format") not in codec.FORMATS:
        raise ValueError("format must be json, xml or binary")
    return data["format"]

@app.errorhandler(ValueError)
def bad_request(e):
    return error(str(e))

@app.get("/")
def home():
    return app.send_static_file("index.html")

@app.post("/api/marshal")
def do_marshal():
    data = body()
    fmt = format_of(data)
    raw = codec.marshal(codec.validate(data.get("record")), fmt)
    return jsonify(format=fmt, size=len(raw), hex=raw.hex(" "),
                   text=None if fmt == "binary" else raw.decode())

@app.post("/api/unmarshal")
def do_unmarshal():
    data = body()
    fmt = format_of(data)
    raw = bytes.fromhex(str(data.get("hex", "")))
    return jsonify(record=codec.unmarshal(raw, fmt))

@app.get("/api/records")
def list_records():
    rows, _ = query("SELECT data FROM records ORDER BY roll")
    return jsonify([{**codec.unmarshal(d, "binary"), "hex": d.hex(" ")} for (d,) in rows])

@app.get("/api/records/<int:roll>")
def get_record(roll):
    rows, _ = query("SELECT data FROM records WHERE roll=?", (roll,))
    return jsonify(codec.unmarshal(rows[0][0], "binary")) if rows else error("Record not found", 404)

@app.post("/api/records")
def create_record():
    record = codec.validate(body())
    try:
        query("INSERT INTO records VALUES(?,?)", (record["roll"], codec.marshal(record, "binary")))
    except sqlite3.IntegrityError:
        return error("This roll number already exists", 409)
    return jsonify(record), 201

@app.put("/api/records/<int:roll>")
def update_record(roll):
    record = codec.validate({**body(), "roll": roll})
    _, count = query("UPDATE records SET data=? WHERE roll=?", (codec.marshal(record, "binary"), roll))
    return jsonify(record) if count else error("Record not found", 404)

@app.delete("/api/records/<int:roll>")
def delete_record(roll):
    _, count = query("DELETE FROM records WHERE roll=?", (roll,))
    return ("", 204) if count else error("Record not found", 404)

if __name__ == "__main__":
    app.run(debug=True)