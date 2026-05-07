"""
ISTIC Borj Cedria — Access Control Backend
Install: pip install flask paho-mqtt flask-cors
Run:     python server.py
"""

import csv
import json
import os
import threading
from datetime import datetime

from flask import Flask, jsonify, request, send_file
from flask_cors import CORS
import paho.mqtt.client as mqtt

# ─── Configuration ─────────────────────────────────────────────
MQTT_BROKER        = "localhost"
MQTT_PORT          = 1883
TOPIC_SCAN         = "rfid/scan"
TOPIC_RESULT       = "rfid/result"
TOPIC_SET_LOCATION = "rfid/set_location"
USERS_CSV          = "users.csv"
LOGS_CSV           = "logs.csv"

# ─── Access rules ──────────────────────────────────────────────
ACCESS_RULES = {
    "Professor": ["entrance", "bibliotheque", "bureau_admin", "salle1", "magazin"],
    "Student":   ["entrance", "bibliotheque", "salle1"],
}

# ─── Flask ─────────────────────────────────────────────────────
app = Flask(__name__)
CORS(app)

# ─── CSV helpers ───────────────────────────────────────────────

def load_users():
    if not os.path.exists(USERS_CSV):
        return []
    with open(USERS_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def save_users(users):
    if not users:
        return
    with open(USERS_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=users[0].keys())
        w.writeheader()
        w.writerows(users)
def load_logs():
    if not os.path.exists(LOGS_CSV):
        return []

    logs = []
    with open(LOGS_CSV, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            clean_row = {}

            for field in LOG_FIELDS:
                value = row.get(field, "")
                if value is None:
                    value = ""
                clean_row[field] = str(value)

            logs.append(clean_row)

    return logs

LOG_FIELDS = [
    "timestamp","uid","name","role","location",
    "action","result","reason","device","image"
]

def append_log(entry):
    exists = os.path.exists(LOGS_CSV)
    with open(LOGS_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)

        if not exists:
            w.writeheader()

        # ensure all fields exist
        clean_entry = {field: entry.get(field, "") for field in LOG_FIELDS}
        w.writerow(clean_entry)

# ─── Access logic ──────────────────────────────────────────────

def process_scan(uid, location, device_id):
    users = load_users()
    now   = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Find user
    user = None
    for u in users:
        if u["uid"].strip().upper() == uid.strip().upper():
            user = u
            break

    # Unknown card
    if user is None:
        append_log({
            "timestamp": now, "uid": uid, "name": "Unknown",
            "role": "-", "location": location, "action": "scan",
            "result": "denied", "reason": "unknown_uid",
            "device": device_id, "image": "unauthorized.jpg",
        })
        return {
            "status": "denied", "uid": uid, "name": "Unknown",
            "role": "", "reason": "unknown_uid", "image": "unauthorized.jpg",
        }

    name    = user["name"]
    role    = user["role"]
    image   = user.get("image", "")
    allowed = [l.strip() for l in user["allowed_locations"].split(";")]
    status  = user.get("status", "outside").strip()

    # Entrance — toggle in/out
    if location == "entrance":
        if status == "outside":
            user["status"]     = "inside"
            user["last_entry"] = now
            action             = "entry"
            new_status         = "inside"
        else:
            user["status"]    = "outside"
            user["last_exit"] = now
            action            = "exit"
            new_status        = "outside"

        save_users(users)
        append_log({
            "timestamp": now, "uid": uid, "name": name, "role": role,
            "location": location, "action": action, "result": "granted",
            "reason": f"status_changed_to_{new_status}",
            "device": device_id, "image": image,
        })
        return {
            "status": "granted", "uid": uid, "name": name, "role": role,
            "action": action, "new_status": new_status, "image": image,
        }

    # Other locations — must be inside first
    if status != "inside":
        append_log({
            "timestamp": now, "uid": uid, "name": name, "role": role,
            "location": location, "action": "access_attempt", "result": "denied",
            "reason": "not_inside_campus", "device": device_id, "image": image,
        })
        return {
            "status": "denied", "uid": uid, "name": name, "role": role,
            "reason": "not_inside_campus", "image": image,
        }

    # Check permissions
    if location in ACCESS_RULES.get(role, []) and location in allowed:
        append_log({
            "timestamp": now, "uid": uid, "name": name, "role": role,
            "location": location, "action": "access", "result": "granted",
            "reason": "authorized", "device": device_id, "image": image,
        })
        return {
            "status": "granted", "uid": uid, "name": name,
            "role": role, "action": "access", "image": image,
        }

    append_log({
        "timestamp": now, "uid": uid, "name": name, "role": role,
        "location": location, "action": "access_attempt", "result": "denied",
        "reason": "unauthorized", "device": device_id, "image": image,
    })
    return {
        "status": "denied", "uid": uid, "name": name, "role": role,
        "reason": "unauthorized", "image": image,
    }

# ─── MQTT ──────────────────────────────────────────────────────

mqtt_client = mqtt.Client(client_id="flask_server")

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print(f"[MQTT] Connected to {MQTT_BROKER}:{MQTT_PORT}")
        client.subscribe(TOPIC_SCAN)
        print(f"[MQTT] Subscribed to {TOPIC_SCAN}")
    else:
        print(f"[MQTT] Failed rc={rc}")

def on_message(client, userdata, msg):
    payload = msg.payload.decode("utf-8")
    print(f"[MQTT] <-- {msg.topic} : {payload}")
    if msg.topic != TOPIC_SCAN:
        return
    try:
        data      = json.loads(payload)
        uid       = data.get("uid", "")
        location  = data.get("location", "entrance")
        device_id = data.get("device_id", "unknown")
    except Exception as e:
        print(f"[ERR] {e}")
        return
    result = process_scan(uid, location, device_id)
    out    = json.dumps(result)
    client.publish(TOPIC_RESULT, out)
    print(f"[MQTT] --> {TOPIC_RESULT} : {out}")

mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message

def start_mqtt():
    mqtt_client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    mqtt_client.loop_forever()

# ─── Flask routes ──────────────────────────────────────────────

@app.route("/")
def dashboard():
    return send_file("dashboard.html")

@app.route("/images/<filename>")
def serve_image(filename):
    return send_file(filename)

@app.route("/users")
def get_users():
    return jsonify([{
        "name":       u.get("name", ""),
        "role":       u.get("role", ""),
        "status":     u.get("status", "outside"),
        "last_entry": u.get("last_entry", ""),
        "last_exit":  u.get("last_exit", ""),
        "allowed":    u.get("allowed_locations", ""),
        "image":      u.get("image", ""),
    } for u in load_users()])

@app.route("/logs")
def get_logs():
    raw_logs = load_logs()
    clean_logs = []

    for log in raw_logs:
        clean_log = {}

        # 🔥 Fix keys AND values
        for k, v in log.items():
            if k is None:
                continue  # skip invalid keys
            clean_log[str(k)] = "" if v is None else str(v)

        clean_logs.append(clean_log)

    clean_logs.reverse()
    return jsonify(clean_logs[:100])

@app.route("/dashboard-data")
def dashboard_data():
    users = load_users()
    logs  = load_logs()
    today = datetime.now().strftime("%Y-%m-%d")
    return jsonify({
        "inside_count":  sum(1 for u in users if u.get("status","").strip() == "inside"),
        "denied_count":  sum(1 for l in logs  if l.get("result") == "denied"),
        "total_scans":   len(logs),
        "granted_today": sum(1 for l in logs  if l.get("result") == "granted"
                             and l.get("timestamp","").startswith(today)),
    })

@app.route("/set-location", methods=["POST"])
def set_location():
    location = request.get_json().get("location", "entrance")
    mqtt_client.publish(TOPIC_SET_LOCATION, location)
    print(f"[API] Location set to: {location}")
    return jsonify({"ok": True, "location": location})

@app.route("/export-logs")
def export_logs():
    if os.path.exists(LOGS_CSV):
        return send_file(LOGS_CSV, as_attachment=True, download_name="access_logs.csv")
    return jsonify({"error": "No logs yet"}), 404

@app.route("/reset-users", methods=["POST"])
def reset_users():
    users = load_users()
    for u in users:
        u["status"]    = "outside"
        u["last_exit"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_users(users)
    print("[API] All users reset to outside")
    return jsonify({"ok": True})

@app.route("/last-scan")
def last_scan():
    logs = load_logs()
    if not logs:
        return jsonify({"scan": None})
    return jsonify({"scan": logs[-1]})
# ─── Entry point ───────────────────────────────────────────────

if __name__ == "__main__":
    threading.Thread(target=start_mqtt, daemon=True).start()
    print("[SERVER] Running on http://0.0.0.0:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)